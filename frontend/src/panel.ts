import { LitElement, html, nothing } from "lit";
import { keyed } from "lit/directives/keyed.js";
import QRCode from "qrcode";
import en from "./i18n/en.json";
import de from "./i18n/de.json";
import { Duplex, endpoint, envelope, type Session } from "./audio/duplex";
import { styles } from "./views/styles";

type Dict = Record<string, string>;
type Hass = {
  language: string;
  callApi: <T>(method: string, path: string, body?: object) => Promise<T>;
};
type Label = string | Record<string, string>;
type Profile = {
  title?: Label;
  subtitle?: Label;
  icon?: string;
  color?: string;
  timeout_s?: number;
  audio_mode?: string;
  camera_entity?: string;
  ringtone?: string;
  vibration?: number[];
  dnd?: boolean;
  tts_message?: string;
  announce?: boolean;
  actions?: { id: string; label: Label; icon: string; hangup: boolean }[];
};
type Device = {
  device_id: string;
  name: string;
  status: string;
  mode: string;
  online: boolean;
  notify: string;
  last_seen: number;
  wake_ms: number;
};
type State = {
  settings: Record<string, string | number>;
  profiles: Record<string, Profile>;
  devices: Device[];
  notify: string[];
  calls: {
    profile: string;
    call_id: string;
    active: boolean;
    available: boolean;
  }[];
  history: Dict[];
};
type Call = Session & Profile & { type: string; snapshot_url: string };
const tabs = ["intercom", "devices", "profiles", "history", "settings"];
const icons = [
  "phone-in-talk",
  "cellphone",
  "card-account-details-outline",
  "history",
  "cog-outline",
];
const icon = (name: string) => html`<ha-icon .icon=${"mdi:" + name}></ha-icon>`;
const date = (s: string | number) =>
  s ? new Date(Number(s) * 1000).toLocaleString() : "—";
const label = (v: Label | undefined, lang: string) =>
  typeof v === "string" ? v : (v?.[lang] ?? v?.en ?? "");
const form = (e: SubmitEvent) => {
  e.preventDefault();
  return Object.fromEntries(new FormData(e.target as HTMLFormElement)) as Dict;
};
class Panel extends LitElement {
  static styles = styles;
  private home?: Hass;
  private state?: State;
  private tab = 0;
  private profile = "intercom";
  private destination = "all";
  private members = new Set<string>();
  private editing = "intercom";
  private ws?: WebSocket;
  private timer = 0;
  private tick = 0;
  private link = "";
  private qr = "";
  private notice = "";
  private ready = false;
  private pending = false;
  private call?: Call;
  private audio?: Duplex;
  private snapshot = "";
  private connecting = false;
  set hass(value: Hass) {
    const first = !this.home;
    const changed = value.language !== this.home?.language;
    this.home = value;
    if (first && this.isConnected) this.start();
    if (changed) this.requestUpdate();
  }
  get lang() {
    const s = this.state?.settings.language;
    return (s === "auto" || !s ? this.home?.language : s)
      ?.toString()
      .startsWith("de")
      ? "de"
      : "en";
  }
  t = (key: string) =>
    (this.lang === "de" ? de : (en as Dict))[key as keyof typeof en] ?? key;
  connectedCallback() {
    super.connectedCallback();
    if (this.home) this.start();
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this.timer);
    this.stop();
    this.ws?.close();
    this.link = this.qr = "";
  }
  private start() {
    clearInterval(this.timer);
    void this.refresh();
    void this.connect();
    this.timer = window.setInterval(() => {
      this.tick++;
      if (this.audio) this.requestUpdate();
      if (this.tick % 12 === 0) {
        void this.refresh();
        if (!this.ready) void this.connect();
        if (this.call && this.audio?.socket)
          this.send("audio.stats", this.audio.stats());
      }
      if (this.tick % 88 === 0 && this.ready) this.send("ping");
    }, 250);
  }
  private control<T>(op: string, args: object = {}) {
    return this.home!.callApi<T>("POST", "callbridge/control", { op, ...args });
  }
  private async refresh() {
    try {
      this.state = await this.control<State>("state");
      this.requestUpdate();
    } catch {
      this.fail();
    }
  }
  private fail() {
    this.notice = "error";
    this.requestUpdate();
  }
  private async run(task: () => Promise<unknown>) {
    try {
      await task();
      this.notice = "saved";
      await this.refresh();
      setTimeout(() => {
        if (this.notice === "saved") this.notice = "";
        this.requestUpdate();
      }, 2500);
    } catch {
      this.fail();
    }
  }
  private async connect() {
    if (this.connecting || this.ready) return;
    this.connecting = true;
    try {
      const { ticket } = await this.control<{ ticket: string }>("ticket");
      if (!this.isConnected) {
        this.connecting = false;
        return;
      }
      const ws = (this.ws = new WebSocket(endpoint("signal")));
      ws.onopen = () => ws.send(envelope("auth", "", { token: ticket }));
      ws.onclose = () => {
        this.ready = this.connecting = false;
        this.stop();
      };
      ws.onmessage = (e) => {
        void this.receive(JSON.parse(e.data));
      };
    } catch {
      this.connecting = false;
      this.fail();
    }
  }
  private send(type: string, data: object = {}, id = this.call?.call_id) {
    if (this.ws?.readyState !== 1) throw Error();
    this.ws.send(envelope(type, id, data));
  }
  private async receive(m: Call) {
    if (m.type === "ready") {
      this.ready = true;
      this.connecting = false;
    }
    if (m.type === "error") {
      if (!this.call) this.stop();
      this.fail();
    }
    if (m.type === "call.hangup" && m.call_id === this.call?.call_id)
      this.stop();
    if (m.type === "call.update" && this.call?.call_id === m.call_id)
      m.type = this.call.type;
    if (["call.invite", "call.active"].includes(m.type)) {
      this.pending = false;
      this.call = m;
      if (m.type === "call.active" && this.audio && !this.audio.socket) {
        try {
          await this.audio.start(m, () => this.hangup(true));
        } catch {
          this.hangup(true);
        }
      }
      if (this.snapshot) URL.revokeObjectURL(this.snapshot);
      this.snapshot = "";
      if (m.snapshot_url) {
        try {
          const r = await fetch(m.snapshot_url, {
            headers: { Authorization: "Bearer " + m.audio_token },
            cache: "no-store",
          });
          if (r.ok && m === this.call)
            this.snapshot = URL.createObjectURL(await r.blob());
        } catch {
          this.fail();
        }
      }
    }
    this.requestUpdate();
  }
  private stop() {
    this.audio?.close();
    this.audio = this.call = undefined;
    this.pending = false;
    if (this.snapshot) URL.revokeObjectURL(this.snapshot);
    this.snapshot = "";
    this.requestUpdate();
  }
  private hangup(error = false) {
    if (this.ready && this.call)
      this.send("call.hangup", { reason: error ? "error" : "remote_hangup" });
    this.stop();
    if (error) this.fail();
  }
  private async dial(id = "") {
    if (this.call || this.pending) return;
    this.pending = true;
    this.notice = "";
    this.requestUpdate();
    try {
      const profile = this.state!.profiles[this.profile];
      if (id || !profile.audio_mode || profile.audio_mode === "two_way") {
        const a = (this.audio = new Duplex());
        await a.prepare();
        if (a !== this.audio) return;
      }
      if (id) this.send("call.join", {}, id);
      else
        this.send(
          "call.start",
          {
            data: {
              target_device:
                this.destination === "group"
                  ? [...this.members]
                  : this.destination,
              profile: this.profile,
            },
          },
          "",
        );
    } catch {
      this.stop();
      this.fail();
    }
  }
  private change(i: number) {
    this.tab = i;
    this.notice = "";
    this.requestUpdate();
  }
  private live(s: State) {
    const t = this.t,
      a = this.audio,
      c = this.call;
    const p = c ?? s.profiles[this.profile] ?? {};
    const stats = a?.stats();
    return html`<section class="split">
      <section>
        <article class="hero">
          ${this.snapshot ? html`<img src=${this.snapshot} alt=${t("live")} />` : html`<ha-icon .icon=${p.icon || "mdi:phone-in-talk"}></ha-icon>`}
          <h2>${c ? label(c.title, this.lang) : t("ready")}</h2>
          <p>
            ${c ? label(c.subtitle, this.lang) + " · " + t(c.type === "call.active" ? "active" : "ringing") : label(p.title, this.lang)}
          </p>
          ${c ? html`<button class="stop" @click=${() => this.hangup()}>${icon("phone-hangup")}${t("end")}</button>` : nothing}
        </article>
        ${
          a
            ? html`<article>
                <section class="two">
                  ${["microphone", "remote"].map((k, i) => html`<label>${t(k)}<meter min="0" max=".4" .value=${a.levels[i]}></meter></label>`)}
                </section>
                <div class="row">
                  <button
                    class=${a.muted ? "on" : ""}
                    @click=${() => (a.muted = !a.muted)}
                  >
                    ${icon("microphone-off")}${t("mute")}
                  </button>
                  <button
                    class=${a.ptt ? "on" : ""}
                    @click=${() => {
                      a.ptt = !a.ptt;
                      a.held = false;
                    }}
                  >
                    ${t("ptt")}
                  </button>
                  ${
                    a.ptt
                      ? html`<button
                          class="hold"
                          @pointerdown=${(e: PointerEvent) => {
                            (e.currentTarget as HTMLElement).setPointerCapture(
                              e.pointerId,
                            );
                            a.held = true;
                          }}
                          @lostpointercapture=${() => (a.held = false)}
                        >
                          ${t("talk")}
                        </button>`
                      : nothing
                  }
                </div>
                <label
                  >${t("volume")}<input
                    type="range"
                    min="0"
                    max="1.5"
                    step=".05"
                    value="1"
                    @input=${(e: Event) => (a.gain.gain.value = Number((e.target as HTMLInputElement).value))}
                /></label>
                <div class="metrics">
                  ${Object.entries({ codec: c?.codec, rtt: stats?.rtt_ms + " ms", buffer: stats?.buffer_ms + " ms", drops: stats?.dropped_frames }).map(([k, v]) => html`<span><small>${t(k)}</small><b>${v}</b></span>`)}
                </div>
              </article>`
            : nothing
        }
      </section>
      <section>
        <article>
          <h2>${t("intercom")}</h2>
          ${
            !s.devices.length
              ? html`<button class="on" @click=${() => this.change(1)}>
                  ${icon("cellphone-plus")}${t("pair")}
                </button>`
              : html` <label
                    >${t("target")}<select
                      @change=${(e: Event) => {
                        this.destination = (
                          e.target as HTMLSelectElement
                        ).value;
                        this.requestUpdate();
                      }}
                    >
                      ${["all", "group", ...s.devices.map((d) => d.device_id)].map((k) => html`<option value=${k} ?selected=${k === this.destination}>${s.devices.find((d) => d.device_id === k)?.name ?? t(k)}</option>`)}
                    </select></label
                  >
                  ${
                    this.destination === "group"
                      ? s.devices.map(
                          (d) =>
                            html`<label class="row"
                              ><input
                                type="checkbox"
                                .checked=${this.members.has(d.device_id)}
                                @change=${() => {
                                  if (this.members.has(d.device_id))
                                    this.members.delete(d.device_id);
                                  else this.members.add(d.device_id);
                                }}
                              />${d.name}</label
                            >`,
                        )
                      : nothing
                  }
                  <label
                    >${t("profile")}<select
                      @change=${(e: Event) => {
                        this.profile = (e.target as HTMLSelectElement).value;
                        this.requestUpdate();
                      }}
                    >
                      ${Object.entries(s.profiles).map(([k, v]) => html`<option value=${k} ?selected=${k === this.profile}>${label(v.title, this.lang) || k}</option>`)}
                    </select></label
                  >
                  <button
                    class="on"
                    ?disabled=${!this.ready || this.pending || !!c}
                    @click=${() => this.dial()}
                  >
                    ${icon("phone")}${t("call")}
                  </button>`
          }
        </article>
        ${s.calls
          .filter((x) => x.call_id !== c?.call_id)
          .map(
            (x) =>
              html`<article>
                <b>${x.profile} · ${t(x.active ? "active" : "ringing")}</b>
                ${x.available ? html`<button @click=${() => this.dial(x.call_id)}>${t("join")}</button>` : nothing}
                <button
                  class="danger"
                  @click=${() => this.run(() => this.control("end", { call_id: x.call_id }))}
                >
                  ${t("end")}
                </button>
              </article>`,
          )}
      </section>
    </section>`;
  }
  private devices(s: State) {
    const t = this.t;
    const pair = (e: SubmitEvent) => {
      const data = form(e);
      void this.run(async () => {
        const { link } = await this.control<{ link: string }>("pair", {
          ...data,
          origin: location.origin,
        });
        this.qr = await QRCode.toDataURL(link, { width: 280, margin: 2 });
        this.link = link;
        setTimeout(() => {
          if (link === this.link) {
            this.qr = this.link = "";
            this.requestUpdate();
          }
        }, 300000);
      });
    };
    return html`<section class="split">
      <section>
        ${s.devices.map(
          (d) =>
            html`<article>
              <div class="between">
                <h2>${d.name}</h2>
                <span class="row"
                  ><i class=${"dot " + (d.online ? "ok" : "")}></i
                  >${t(d.status)}</span
                >
              </div>
              <small>${d.notify}<br /><code>${d.device_id}</code></small>
              <div class="metrics">
                <span><small>${t("last")}</small>${date(d.last_seen)}</span
                ><span
                  ><small>${t("tier")}</small>${d.online ? 2 : 1} ·
                  ${d.mode || "—"}</span
                ><span
                  ><small>${t("latency")}</small>${d.wake_ms ?? "—"} ms</span
                >
              </div>
              <div class="row">
                <button
                  @click=${() => this.run(() => this.home!.callApi("POST", "callbridge/calls", { target_device: d.device_id, audio_mode: "alert_only", wake_tier_override: 1 }))}
                >
                  ${icon("bell-ring-outline")}${t("test")}
                </button>
                <button
                  class="danger"
                  @click=${() => {
                    if (confirm(t("confirm")))
                      void this.run(() =>
                        this.home!.callApi(
                          "DELETE",
                          "callbridge/devices?device_id=" +
                            encodeURIComponent(d.device_id),
                        ),
                      );
                  }}
                >
                  ${t("revoke")}
                </button>
              </div>
            </article>`,
        )}
      </section>
      <form @submit=${pair}>
        <article>
          <h2>${t("pair")}</h2>
          <p>${t("pairHint")}</p>
          <label
            >${t("name")}<input name="name" required maxlength="64"
          /></label>
          <label
            >${t("notify")}<select name="notify" required>
              ${s.notify.map((n) => html`<option>${n}</option>`)}
            </select></label
          >
          <button class="on" ?disabled=${!s.notify.length}>
            ${icon("qrcode")}${t("createLink")}
          </button>
          ${this.link ? html`<img src=${this.qr} alt=${t("pair")} /><a href=${this.link}>${t("open")}</a><input readonly .value=${this.link} @click=${(e: Event) => (e.target as HTMLInputElement).select()} />` : nothing}
        </article>
      </form>
    </section>`;
  }
  private input(
    name: string,
    value: string | number = "",
    type = "text",
    key = name,
    suffix = "",
  ) {
    return html`<label
      >${this.t(key)} ${suffix}<input
        name=${name}
        type=${type}
        .value=${String(value)}
    /></label>`;
  }
  private select(name: string, values: string[], value: string) {
    return html`<label
      >${this.t(name)}<select name=${name}>
        ${values.map((v) => html`<option value=${v} ?selected=${value === v}>${this.t(v)}</option>`)}
      </select></label
    >`;
  }
  private profiles(s: State) {
    const t = this.t,
      k = this.editing,
      p = s.profiles[k] ?? {};
    const check = (name: string, value = false, key = name) =>
      html`<label class="row"
        ><input
          type="checkbox"
          name=${name}
          ?checked=${value}
        />${t(key)}</label
      >`;
    const pair = (name: string, v?: Label, key = name) =>
      html`<section class="two">
        ${["en", "de"].map((lang) => this.input(name + lang, label(v, lang), "text", key, lang.toUpperCase()))}
      </section>`;
    const save = (e: SubmitEvent) => {
      const f = form(e);
      const both = (k: string) => ({
        en: f[k + "en"] || f[k + "de"],
        de: f[k + "de"] || f[k + "en"],
      });
      const fields = {
        title: both("title"),
        subtitle: both("subtitle"),
        icon: f.icon,
        color: f.color,
        timeout_s: +f.timeout_s,
        audio_mode: f.audio_mode,
        camera_entity: f.camera_entity,
        ringtone: f.ringtone,
        dnd: !!f.dnd,
        announce: !!f.announce,
        tts_message: f.tts_message,
        vibration: f.vibration ? f.vibration.split(",").map(Number) : [],
        actions: [0, 1, 2]
          .filter((i) => f["a" + i])
          .map((i) => ({
            id: f["a" + i],
            label: both("l" + i),
            icon: f["i" + i],
            hangup: !!f["h" + i],
          })),
      };
      void this.run(async () => {
        await this.control("profile", { id: f.id, fields });
        this.editing = f.id;
      });
    };
    return html`<section>
      <div class="row">
        ${[...Object.keys(s.profiles), ""].map(
          (id) =>
            html`<button
              class=${id === k ? "on" : ""}
              @click=${() => {
                this.editing = id;
                this.requestUpdate();
              }}
            >
              ${id || t("new")}
            </button>`,
        )}
      </div>
      ${keyed(
        k,
        html`<form @submit=${save}>
          <article>
            ${this.input("id", k)}${pair("title", p.title)}${pair("subtitle", p.subtitle)}
            <section class="two">
              ${this.input("icon", p.icon || "mdi:phone")}${this.input("color", p.color || "#13766c", "color")}
              ${this.select("audio_mode", ["two_way", "one_way_in", "alert_only"], p.audio_mode || "two_way")}${this.input("timeout_s", p.timeout_s ?? 30, "number")}
              ${this.input("camera_entity", p.camera_entity)}${this.input("ringtone", p.ringtone)}${this.input("vibration", p.vibration?.join(","))}${this.input("tts_message", p.tts_message)}
              ${check("dnd", p.dnd)}${check("announce", p.announce)}
            </section>
            <h3>${t("actions")}</h3>
            ${[0, 1, 2].map((i) => {
              const a = p.actions?.[i];
              return html`<hr />
                <section class="two">
                  ${this.input("a" + i, a?.id, "text", "action", String(i + 1))}${this.input("i" + i, a?.icon, "text", "icon")}
                </section>
                ${pair("l" + i, a?.label, "label")}${check("h" + i, a?.hangup, "end")}`;
            })}
            <div class="row">
              <button class="on">${t("save")}</button> ${
                k && k !== "intercom"
                  ? html`<button
                      type="button"
                      class="danger"
                      @click=${() => {
                        if (confirm(t("confirm")))
                          void this.run(async () => {
                            await this.control("delete", { id: k });
                            this.editing = this.profile = "intercom";
                          });
                      }}
                    >
                      ${t("delete")}
                    </button>`
                  : nothing
              }
            </div>
          </article>
        </form>`,
      )}
    </section>`;
  }
  private history(s: State) {
    const download = async () => {
      const d = await this.control("diagnostics");
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }),
      );
      a.download = "callbridge.json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    return html`<article>
      <div class="between">
        <h2>${this.t("history")}</h2>
        <button @click=${download}>
          ${icon("download")}${this.t("diagnostics")}
        </button>
      </div>
      ${
        !s.history.length
          ? html`<p>${this.t("empty")}</p>`
          : html`<div class="table">
              <table>
                <thead>
                  <tr>
                    ${["time", "profile", "name", "tier", "latency", "result", "actions", "rtt"].map((k) => html`<th>${this.t(k)}</th>`)}
                  </tr>
                </thead>
                <tbody>
                  ${s.history
                    .slice()
                    .reverse()
                    .map(
                      (r) =>
                        html`<tr>
                          <td>${date(r.time)}</td>
                          <td>${r.profile}</td>
                          <td>
                            ${s.devices.find((d) => d.device_id === r.device_id)?.name ?? "—"}
                          </td>
                          <td>${r.tier}</td>
                          <td>${r.wake_ms ?? "—"} ms</td>
                          <td>${this.t(r.result)}</td>
                          <td>${r.action}</td>
                          <td>${r.rtt_ms ?? "—"} ms</td>
                        </tr>`,
                    )}
                </tbody>
              </table>
            </div>`
      }
    </article>`;
  }
  private settings(s: State) {
    const nums = ["jitter_ms", "retention_days", "max_duration_s", "max_calls"];
    const save = (e: SubmitEvent) => {
      const fields: Record<string, string | number> = form(e);
      nums.forEach((k) => (fields[k] = Number(fields[k])));
      void this.run(() => this.control("settings", { fields }));
    };
    return html`<form @submit=${save}>
      <article>
        <h2>${this.t("settings")}</h2>
        <section class="two">
          ${this.select("language", ["auto", "en", "de"], String(s.settings.language))}
          ${this.select("codec", ["opus", "pcm16"], String(s.settings.codec))}
          ${nums.map((k) => this.input(k, s.settings[k], "number"))}
        </section>
        ${this.input("relay_base_url", s.settings.relay_base_url, "url")}
        <div><button class="on">${this.t("save")}</button></div>
      </article>
    </form>`;
  }
  render() {
    const s = this.state;
    return html`<main>
      <header>
        <button
          aria-label=${this.t("menu")}
          @click=${() => this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }))}
        >
          ${icon("menu")}
        </button>
        <h1>CallBridge</h1>
        <i class=${"dot " + (this.ready ? "ok" : "")}></i>
      </header>
      <nav>
        ${tabs.map((key, i) => html`<button aria-current=${String(i === this.tab)} @click=${() => this.change(i)}>${icon(icons[i])}${this.t(key)}</button>`)}
      </nav>
      ${this.notice ? html`<p role="status" class=${"note " + (this.notice === "error" ? "danger" : "")}>${this.t(this.notice)}</p>` : nothing}
      ${s ? [this.live, this.devices, this.profiles, this.history, this.settings][this.tab].call(this, s) : nothing}
    </main>`;
  }
}
if (!customElements.get("callbridge-panel"))
  customElements.define("callbridge-panel", Panel);

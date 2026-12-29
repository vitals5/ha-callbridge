import { html, nothing } from "lit";
import { keyed } from "lit/directives/keyed.js";

declare const __MDI_NAMES__: string[];
const common = [
  "doorbell",
  "doorbell-video",
  "bell",
  "door",
  "lock",
  "lock-open",
  "camera",
  "video",
  "phone",
  "alarm-light",
  "check",
  "lightbulb",
  "water",
  "home",
  "gate",
  "microphone",
  "volume-high",
  "speaker",
];
const iconNames = [
  ...new Set([
    ...common,
    ...(typeof __MDI_NAMES__ === "undefined" ? [] : __MDI_NAMES__),
  ]),
];

export type Catalog = {
  states?: Record<string, { state?: string; attributes: { friendly_name?: string } }>;
  services?: Record<string, Record<string, { name?: string }>>;
};
type Execution = {
  service: string;
  entity_id?: string;
  data?: Record<string, unknown>;
};
type Button = {
  id: string;
  label: Label;
  icon?: string;
  hangup?: boolean;
  execute?: Execution;
};
type Label = string | Record<string, string>;
export type Profile = {
  title?: Label;
  subtitle?: Label;
  icon?: string;
  color?: string;
  timeout_s?: number;
  audio_mode?: string;
  camera_entity?: string;
  fallback_entity?: string;
  fixed_entity?: boolean;
  extra_cameras?: string[];
  audio_peer?: string;
  output?: string;
  ringtone?: string;
  vibration?: number[];
  dnd?: boolean;
  tts_message?: string;
  announce?: boolean;
  actions?: Button[];
};
export const label = (v: Label | undefined, lang: string) =>
  typeof v === "string" ? v : (v?.[lang] ?? v?.en ?? "");

const detectorToken = "{entity_value}";
const hasToken = (text: string) => /\{entity_(value|name)\}/.test(text);
export function previewText(text: string, name: string, value: string) {
  return Array.from(
    text.replace(/\{entity_(value|name)\}/g, (token) =>
      token === detectorToken ? value : name,
    ),
  ).slice(0, 256).join("");
}

const presets = [
  "script.turn_on",
  "scene.turn_on",
  "automation.trigger",
  "button.press",
  "input_button.press",
  "switch.toggle",
  "light.toggle",
  "switch.turn_on",
  "switch.turn_off",
  "light.turn_on",
  "light.turn_off",
];
const identifier = /^[a-zA-Z0-9_-]{1,64}$/;
export function profileId(title: string) {
  return title
    .toLowerCase()
    .replaceAll("ß", "ss")
    .normalize("NFD")
    .replace(/\p{Mark}/gu, "")
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "")
    .slice(0, 64);
}

export function search(catalog: Catalog, domain: string, query: string) {
  const match = (id: string, name: string) =>
    (name + " " + id).toLowerCase().includes(query.trim().toLowerCase());
  const rows: { id: string; name: string }[] = [];
  if (domain === "icons") {
    return iconNames
      .filter((name) => match("mdi:" + name, ""))
      .sort(
        (a, b) => Number("mdi:" + b === query) - Number("mdi:" + a === query),
      )
      .slice(0, 40)
      .map((name) => ({ id: "mdi:" + name, name: "mdi:" + name }));
  }
  if (domain === "services") {
    for (const [key, services] of Object.entries(catalog.services ?? {})) {
      for (const [service, info] of Object.entries(services)) {
        const id = key + "." + service,
          name = info.name || id;
        if (!presets.includes(id) && match(id, name)) rows.push({ id, name });
      }
    }
  } else {
    for (const [id, state] of Object.entries(catalog.states ?? {})) {
      if (domain && !id.startsWith(domain + ".")) continue;
      const name = state.attributes.friendly_name || id;
      if (match(id, name)) rows.push({ id, name });
    }
  }
  return rows.sort((a, b) => a.name.localeCompare(b.name)).slice(0, 30);
}

const patterns: Record<string, string> = {
  regular: "",
  shortPulse: "250, 900",
  doublePulse: "300, 180, 300, 1100",
  longPulse: "900, 600",
  noPulse: "0",
};

type Translate = (key: string) => string;
type Save = (id: string, fields?: Profile, create?: boolean) => Promise<void>;
type DraftButton = Button & { json: string };
export class ProfileEditor {
  private id = "intercom";
  private previous = "intercom";
  private draft?: Profile;
  private buttons: DraftButton[] = [];
  private customId = "";
  private vibration = "";
  private pattern = "regular";
  private dirty = false;
  private saving = false;
  private status = "";
  private picker = "";
  private query = "";
  constructor(private redraw: () => void) {}
  get previewEntity() {
    return this.draft?.fallback_entity;
  }
  private change() {
    this.status = "";
    this.dirty = true;
    this.redraw();
  }
  private load(id: string, p: Profile = {}) {
    if (this.id) this.previous = this.id;
    this.id = id;
    this.customId = id;
    this.draft = structuredClone(p);
    this.buttons = (this.draft.actions ?? []).map((a) => ({
      ...a,
      json: a.execute?.data ? JSON.stringify(a.execute.data, null, 2) : "",
    }));
    this.vibration = p.vibration?.join(", ") ?? "";
    this.pattern =
      Object.keys(patterns).find((k) => patterns[k] === this.vibration) ??
      "customPulse";
    this.status = this.picker = this.query = "";
    this.dirty = false;
    this.redraw();
  }

  private lookup(
    t: Translate,
    h: Catalog,
    key: string,
    title: string,
    domain: string,
    value: string | undefined,
    set: (s: string) => void,
  ) {
    const active = this.picker === key;
    const symbols = domain === "icons";
    const term = symbols
      ? this.query
          .toLowerCase()
          .replace(/tür(klingel)?|klingel/g, "doorbell")
          .replace(/schloss/g, "lock")
          .replace(/kamera/g, "camera")
          .replace(/telefon/g, "phone")
          .replace(/licht/g, "light")
          .replace(/glocke/g, "bell")
          .replace(/haus/g, "home")
          .replace(/wasser/g, "water")
          .replace(/öffnen/g, "open")
          .replace(/lautsprecher/g, "speaker")
      : this.query;
    const used = [
      this.draft?.camera_entity,
      ...(this.draft?.extra_cameras ?? []),
    ];
    const rows = active
      ? search(h, domain, term).filter(
          (r) => domain !== "camera" || !used.includes(r.id),
        )
      : [];
    const name = value
      ? h.states?.[value]?.attributes.friendly_name
      : undefined;
    const pick = (id: string) => {
      this.picker = this.query = "";
      set(id);
      this.change();
    };
    const close = () => {
      this.picker = this.query = "";
      this.redraw();
    };
    return html`<div
      class="lookup"
      @focusout=${(e: FocusEvent) => {
        if (
          active &&
          e.relatedTarget &&
          !(e.currentTarget as HTMLElement).contains(e.relatedTarget as Node)
        )
          close();
      }}
    >
      ${
        value
          ? html`<div class="field-title">${title}</div>
              <div class="chosen">
                <div>
                  ${symbols ? html`<ha-icon .icon=${value}></ha-icon> ` : nothing}<strong>${name ?? value}</strong>${name ? html`<small>${value}</small>` : nothing}
                </div>
                <button
                  type="button"
                  aria-label=${t("clear") + " " + title}
                  @click=${() => pick("")}
                >
                  ×
                </button>
              </div>`
          : html`<label
              >${title}<input
                type="search"
                name=${key}
                autocomplete="off"
                placeholder=${t("search")}
                .value=${active ? this.query : ""}
                @focus=${() => {
                  this.picker = key;
                  this.query = "";
                  this.redraw();
                }}
                @input=${(e: Event) => {
                  this.picker = key;
                  this.query = (e.target as HTMLInputElement).value;
                  this.redraw();
                }}
                @keydown=${(e: KeyboardEvent) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    if (rows[0]) pick(rows[0].id);
                  }
                  if (e.key === "Escape") {
                    close();
                    (e.target as HTMLElement).blur();
                  }
                }}
            /></label>`
      }
      ${
        active
          ? html`<div class="matches">
              ${rows.length ? rows.map((r) => html`<button type="button" class=${symbols ? "symbol" : ""} @click=${() => pick(r.id)}>${symbols ? html`<ha-icon .icon=${r.id}></ha-icon>` : nothing}${r.name}${r.id !== r.name ? html`<small>${r.id}</small>` : nothing}</button>`) : html`<small>${t("noMatches")}</small>`}
              <button type="button" @click=${close}>${t("cancel")}</button>
            </div>`
          : nothing
      }
    </div>`;
  }

  render(
    profiles: Record<string, Profile>,
    h: Catalog,
    t: Translate,
    lang: string,
    save: Save,
  ) {
    if (!this.draft) this.load(this.id, profiles[this.id]);
    const p = this.draft!,
      id = this.id;
    const selectProfile = (key: string) => {
      if (!this.dirty || confirm(t("discard"))) this.load(key, profiles[key]);
      else this.redraw();
    };
    const field = (
      key: string,
      value: string,
      set: (s: string) => void,
      required = false,
      type = "text",
    ) =>
      html` <label
        >${t(key)}<input
          name=${key}
          .value=${value}
          type=${type}
          maxlength="256"
          ?required=${required}
          @input=${(e: Event) => {
            set((e.target as HTMLInputElement).value);
            this.change();
          }}
      /></label>`;
    const detectorValue = p.fallback_entity
      ? (h.states?.[p.fallback_entity]?.state ?? "unknown")
      : t("valueExample");
    const detector = p.fallback_entity
      ? h.states?.[p.fallback_entity]?.attributes.friendly_name ||
        p.fallback_entity.split(".")[1]?.replaceAll("_", " ") ||
        t("detectorExample")
      : t("detectorExample");
    const hasDetector = [
      label(p.title, lang),
      label(p.subtitle, lang),
      p.tts_message ?? "",
    ].some(hasToken);
    const message = (key: "title" | "subtitle" | "tts_message") => {
      const value = label(p[key], lang);
      const change = (v: string) => {
        p[key] = v;
        this.change();
      };
      return html`<div class="message-field">
        <div class="between">
          <label for=${"message-" + key}>${t(key)}</label>
          <button
            type="button"
            class="insert"
            aria-label=${t("insertValue") + " · " + t(key)}
            @click=${(event: Event) => {
              const input = (event.currentTarget as HTMLButtonElement)
                .closest(".message-field")!
                .querySelector("input")!;
              if (
                input.value.length -
                  (input.selectionEnd! - input.selectionStart!) +
                  detectorToken.length >
                input.maxLength
              ) {
                this.status = "messageTooLong";
                this.redraw();
                return;
              }
              input.setRangeText(
                detectorToken,
                input.selectionStart!,
                input.selectionEnd!,
                "end",
              );
              change(input.value);
              input.focus();
            }}
          >
            <ha-icon icon="mdi:plus"></ha-icon>${t("entityValue")}
          </button>
        </div>
        <input
          id=${"message-" + key}
          name=${key}
          type="text"
          maxlength="256"
          .value=${value}
          ?required=${key === "title"}
          @input=${(event: Event) => change((event.target as HTMLInputElement).value)}
        />
        ${hasToken(value) ? html`<small>${t("example")} · ${previewText(value, detector, detectorValue)}</small>` : nothing}
        ${key === "subtitle" && !value.trim() ? html`<small>${t("subtitleHint")}</small>` : nothing}
      </div>`;
    };

    const checkbox = (
      key: string,
      checked: boolean | undefined,
      set: (v: boolean) => void,
    ) =>
      html` <label class="row"
        ><input
          type="checkbox"
          .checked=${!!checked}
          @change=${(e: Event) => {
            set((e.target as HTMLInputElement).checked);
            this.change();
          }}
        />${t(key)}</label
      >`;
    const select = (
      key: string,
      values: string[],
      value: string,
      set: (s: string) => void,
    ) =>
      html` <label
        >${t(key)}<select
          name=${key}
          @change=${(e: Event) => {
            set((e.target as HTMLSelectElement).value);
            this.change();
          }}
        >
          ${values.map((v) => html`<option value=${v} .selected=${value === v}>${t(v)}</option>`)}
        </select></label
      >`;
    const lookup = this.lookup.bind(this, t, h);
    const button = (a: DraftButton, i: number) => {
      const x = a.execute,
        preset = !!x && presets.includes(x.service);
      return keyed(
        a,
        html`<section class="button-card">
          <div class="between">
            <strong>${t("button")} ${i + 1}</strong>
            <button
              type="button"
              class="danger flat"
              @click=${() => {
                this.buttons.splice(i, 1);
                this.picker = "";
                this.change();
              }}
            >
              ${t("remove")}
            </button>
          </div>
          ${field("label", label(a.label, lang), (v) => (a.label = v), true)}
          ${select(
            "behavior",
            ["eventOnly", ...presets, "custom"],
            x ? (preset ? x.service : "custom") : "eventOnly",
            (v) => {
              a.execute =
                v === "eventOnly"
                  ? undefined
                  : { service: v === "custom" ? "" : v };
              a.json = this.picker = "";
            },
          )}
          ${
            !x
              ? html`<small>${t("eventHint")}</small>`
              : html`
                  ${
                    !preset
                      ? lookup(
                          "service" + i,
                          t("service"),
                          "services",
                          x.service,
                          (v) => {
                            x.service = v;
                            delete x.entity_id;
                          },
                        )
                      : nothing
                  }
                  ${
                    x.service
                      ? lookup(
                          "entity" + i,
                          t(preset ? "entity" : "optionalEntity"),
                          preset ? x.service.split(".")[0] : "",
                          x.entity_id,
                          (v) => {
                            if (v) x.entity_id = v;
                            else delete x.entity_id;
                          },
                        )
                      : nothing
                  }
                  <small>${t("directHint")}</small>
                `
          }
          ${checkbox("afterPress", a.hangup, (v) => (a.hangup = v))}
          <details>
            <summary>${t("buttonOptions")}</summary>
            <section>
              ${field("action", a.id, (v) => (a.id = v))}${lookup("action_icon" + i, t("icon"), "icons", a.icon, (v) => (a.icon = v))}
              ${
                x
                  ? html`<label
                      >${t("parameters")}<textarea
                        rows="4"
                        .value=${a.json}
                        placeholder="{}"
                        @input=${(e: Event) => {
                          a.json = (e.target as HTMLTextAreaElement).value;
                          this.change();
                        }}
                      ></textarea>
                    </label>`
                  : nothing
              }
            </section>
          </details>
        </section>`,
      );
    };
    const tones = ["ringDefault", "device", "notification", "alarm", "silent"];
    const tone = p.ringtone || "ringDefault";
    const title = label(p.title, lang).trim();
    const key = this.customId.trim() || profileId(title);
    const persist = async (remove = false) => {
      if (this.saving) return;
      const error = (msg: string) => {
        this.status = msg;
        this.redraw();
      };
      if (remove && !confirm(t("confirm"))) return;
      if (!remove) {
        if (!p.camera_entity && p.extra_cameras?.length)
          return error("mainRequired");
        if (!title || !identifier.test(key)) return error("invalidId");
        if (!id && Object.hasOwn(profiles, key)) return error("duplicateId");
        if (
          this.pattern === "customPulse" &&
          !/^\s*\d+(\s*,\s*\d+)*\s*$/.test(this.vibration)
        )
          return error("invalidVibration");
        p.vibration = this.vibration.trim()
          ? this.vibration.split(",").map(Number)
          : [];
        if (
          p.vibration.length > 16 ||
          p.vibration.some((n) => !Number.isInteger(n) || n < 0 || n > 5000)
        )
          return error("invalidVibration");
        const actions: Button[] = [];
        for (const { json, ...a } of this.buttons) {
          if (
            !identifier.test(a.id) ||
            actions.some((b) => a.id === b.id) ||
            !label(a.label, lang).trim()
          )
            return error("invalidButton");
          if (a.execute) {
            const x = a.execute;
            if (!x.service || (presets.includes(x.service) && !x.entity_id))
              return error("missingAction");
            try {
              const data = JSON.parse(json.trim() || "{}");
              if (
                !data ||
                typeof data !== "object" ||
                Array.isArray(data) ||
                "entity_id" in data
              )
                throw Error();
              if (Object.keys(data).length) x.data = data;
              else delete x.data;
            } catch {
              return error("invalidData");
            }
          }
          actions.push(a);
        }
        p.actions = actions;
      }
      this.saving = true;
      this.redraw();
      try {
        await save(key, remove ? undefined : p, !id);
        if (remove) this.load("intercom", profiles.intercom);
        else this.load(key, p);
        this.status = "saved";
      } catch {
        this.status = "error";
      } finally {
        this.saving = false;
        this.redraw();
      }
    };
    return html`<section class="editor">
      <div class="profile-bar">
        <select
          aria-label=${t("profile")}
          .disabled=${this.saving}
          @change=${(e: Event) => {
            const s = e.target as HTMLSelectElement;
            const key = s.value;
            s.value = id;
            selectProfile(key);
          }}
        >
          ${Object.entries(profiles).map(([k, v]) => html`<option value=${k} .selected=${id === k}>${label(v.title, lang) || k} · ${k}</option>`)}
          ${!id ? html`<option value="" selected>${t("new")}</option>` : nothing}
        </select>
        <button
          type="button"
          ?disabled=${this.saving}
          @click=${() => selectProfile(id ? "" : this.previous)}
        >
          ${id ? "+ " + t("new") : t("cancel")}
        </button>
      </div>
      ${keyed(
        p,
        html`<form
          @submit=${(e: Event) => {
            e.preventDefault();
            void persist();
          }}
        >
          <fieldset class="profile-grid" ?disabled=${this.saving}>
            <section>
              <article>
                <h2>${t("profile")}</h2>
                ${message("title")} ${message("subtitle")}
                <section class="mode-grid">
                  ${select("audio_mode", ["two_way", "one_way_in", "alert_only"], p.audio_mode ?? "two_way", (v) => (p.audio_mode = v))}
                  <label
                    >${t("timeout_s")}<input
                      type="number"
                      min="10"
                      max="120"
                      required
                      .value=${String(p.timeout_s ?? 30)}
                      @input=${(e: Event) => {
                        p.timeout_s = Number(
                          (e.target as HTMLInputElement).value,
                        );
                        this.change();
                      }}
                  /></label>
                </section>
                ${p.audio_mode !== "one_way_in" ? checkbox("announce", p.announce, (v) => (p.announce = v)) : nothing}
                ${message("tts_message")}
                <small
                  >${t(p.audio_mode === "one_way_in" || p.announce ? "speakRinging" : p.audio_mode === "alert_only" ? "speakAlert" : "speakAnswer")}</small
                >
                ${
                  hasDetector || p.fallback_entity
                    ? html`
                        <section class="detector-source">
                          <small>${t("detectorHint")}</small>
                          ${lookup(
                            "fallback_entity",
                            t("fallbackEntity"),
                            "",
                            p.fallback_entity,
                            (v) => {
                              if (v) p.fallback_entity = v;
                              else {
                                delete p.fallback_entity;
                                delete p.fixed_entity;
                              }
                            },
                          )}
                          ${p.fallback_entity
                            ? checkbox("fixedEntity", p.fixed_entity, (v) => (p.fixed_entity = v))
                            : nothing}
                        </section>
                      `
                    : nothing
                }
                ${lookup("camera_entity", t("camera_entity"), "camera", p.camera_entity, (v) => (p.camera_entity = v))}
                ${
                  p.camera_entity || p.extra_cameras?.length
                    ? html`
                        <small>${t("cameraHint")}</small>
                        ${(p.extra_cameras ?? []).map((camera, i) => lookup("extra_" + i, t("camera") + " " + (i + 2), "camera", camera, () => p.extra_cameras!.splice(i, 1)))}
                        ${
                          p.camera_entity && (p.extra_cameras?.length ?? 0) < 4
                            ? lookup(
                                "extra_camera",
                                t("extraCamera"),
                                "camera",
                                "",
                                (v) => {
                                  if (v) (p.extra_cameras ??= []).push(v);
                                },
                              )
                            : nothing
                        }
                      `
                    : nothing
                }
                ${
                  p.camera_entity && (p.audio_mode ?? "two_way") === "two_way"
                    ? html`${select("audio_peer", ["camera", "panel"], p.audio_peer ?? "camera", (v) => (p.audio_peer = v))}
                        <small
                          >${t(p.audio_peer === "panel" ? "browserHint" : "talkbackHint")}</small
                        >`
                    : nothing
                }
                ${select("output", ["auto", "speaker", "earpiece", "headset"], p.output ?? "auto", (v) => (p.output = v))}
                ${!p.output || p.output === "auto" ? html`<small>${t("outputHint")}</small>` : nothing}
                <details>
                  <summary>${t("more")}</summary>
                  <section>
                    ${lookup("icon", t("icon"), "icons", p.icon, (v) => (p.icon = v))}
                    ${field("color", p.color ?? "#13766c", (v) => (p.color = v), false, "color")}
                    ${select(
                      "ringtone",
                      tones.includes(tone) ? tones : [...tones, "savedTone"],
                      tones.includes(tone) ? tone : "savedTone",
                      (v) => {
                        if (v !== "savedTone")
                          p.ringtone = v === "ringDefault" ? "" : v;
                      },
                    )}
                    ${select(
                      "pattern",
                      [...Object.keys(patterns), "customPulse"],
                      this.pattern,
                      (v) => {
                        this.pattern = v;
                        if (v !== "customPulse") this.vibration = patterns[v];
                      },
                    )}
                    ${this.pattern === "customPulse" ? html`${field("vibration", this.vibration, (v) => (this.vibration = v))}<small>${t("pulseHint")}</small>` : nothing}
                    ${checkbox("dnd", p.dnd, (v) => (p.dnd = v))}
                  </section>
                </details>
                <details>
                  <summary>${t("id")} · ${key}</summary>
                  ${id ? html`<code>${id}</code>` : field("id", this.customId, (v) => (this.customId = v))}
                </details>
              </article>
            </section>
            <article>
              <div class="between">
                <h2>${t("actions")}</h2>
                <small>${this.buttons.length} / 3</small>
              </div>
              ${!this.buttons.length ? html`<p>${t("buttonHint")}</p>` : nothing}
              ${this.buttons.map(button)}
              ${
                this.buttons.length < 3
                  ? html`<button
                      type="button"
                      @click=${() => {
                        let n = 1;
                        while (this.buttons.some((a) => a.id === "action_" + n))
                          n++;
                        this.buttons.push({
                          id: "action_" + n,
                          label: "",
                          json: "",
                        });
                        this.change();
                      }}
                    >
                      + ${t("addButton")}
                    </button>`
                  : nothing
              }
            </article>
          </fieldset>
          <div class="editor-footer">
            ${this.status ? html`<span role="status" class=${this.status === "saved" ? "" : "danger"}>${t(this.status)}</span>` : nothing}
            ${id && id !== "intercom" ? html`<button type="button" class="danger flat" @click=${() => persist(true)}>${t("delete")}</button>` : nothing}
            <button class="on" ?disabled=${this.saving}>${t("save")}</button>
          </div>
        </form>`,
      )}
    </section>`;
  }
}

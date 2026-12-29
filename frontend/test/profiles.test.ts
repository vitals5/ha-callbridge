import { test } from "node:test";
import assert from "node:assert/strict";
import { label, previewText, profileId, search } from "../src/views/profiles";

test("profile titles and legacy labels follow the panel locale", () => {
  assert.equal(profileId("Haustür Straße 3"), "haustur_strasse_3");
  assert.equal(label("Front", "de"), "Front");
  assert.equal(label({ de: "Haustür", en: "Door" }, "de"), "Haustür");
  assert.equal(label({ de: "Haustür", en: "Door" }, "en"), "Door");
});
test("lookup filters by domain and searches names and IDs", () => {
  const catalog = {
    states: {
      "camera.entry": { attributes: { friendly_name: "Vorgarten" } },
      "camera.back": { attributes: {} },
      "script.entry": { attributes: { friendly_name: "Vorgarten" } },
    },
    services: {
      light: { turn_on: {}, toggle: {} },
      notify: { send_message: { name: "Push" } },
    },
  };
  assert.deepEqual(search(catalog, "camera", "VORG"), [
    { id: "camera.entry", name: "Vorgarten" },
  ]);
  assert.equal(search(catalog, "camera", "entry").length, 1);
  assert.equal(search(catalog, "script", "entry")[0].id, "script.entry");
  assert.equal(search(catalog, "camera", "back")[0].name, "camera.back");
  assert.equal(
    search(catalog, "services", "push")[0].id,
    "notify.send_message",
  );
  assert.equal(search(catalog, "services", "light").length, 0);
});

test("icon results include IDs and support exact names", () => {
  assert.equal(search({}, "icons", "mdi:doorbell")[0].id, "mdi:doorbell");
  assert.ok(
    search({}, "icons", "bell").some((x) => x.id === "mdi:doorbell-video"),
  );
});

test("preview substitutes detector names literally and only in placeholders", () => {
  assert.equal(
    previewText("Alarm at {entity_name} ({entity_name})", "Door $&", "on"),
    "Alarm at Door $& (Door $&)",
  );
  assert.equal(previewText("Door alert", "Kitchen", "on"), "Door alert");
});

test("preview renders entity states without reinterpreting their contents", () => {
  assert.equal(
    previewText("{entity_name} · {entity_value}", "Alarm", "{entity_name} $&"),
    "Alarm · {entity_name} $&",
  );
  assert.equal(previewText("{entity_value}", "Counter", "0"), "0");
});

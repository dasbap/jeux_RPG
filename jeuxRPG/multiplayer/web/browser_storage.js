"use strict";

globalThis.requestRpgStoragePersistence = async function (storage = globalThis.navigator?.storage) {
  if (!storage || typeof storage.persist !== "function") {
    return {supported: false, granted: false, persisted: false, usage: null, quota: null};
  }
  const granted = await storage.persist();
  const persisted = typeof storage.persisted === "function"
    ? await storage.persisted()
    : Boolean(granted);
  const estimate = typeof storage.estimate === "function"
    ? await storage.estimate()
    : {};
  return {
    supported: true,
    granted: Boolean(granted),
    persisted: Boolean(persisted),
    usage: Number.isFinite(estimate.usage) ? estimate.usage : null,
    quota: Number.isFinite(estimate.quota) ? estimate.quota : null,
  };
};

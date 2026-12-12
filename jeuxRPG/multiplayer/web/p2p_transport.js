"use strict";

(() => {
  const MAX_MESSAGE_BYTES = 16384;
  const PROTOCOL_VERSION = 1;

  function validateEnvelope(value, sessionId) {
    if (!value || typeof value !== "object" || Array.isArray(value)) return false;
    if (value.protocol !== PROTOCOL_VERSION || value.session_id !== sessionId) return false;
    if (!Number.isSafeInteger(value.sequence) || value.sequence < 1) return false;
    if (!Number.isSafeInteger(value.epoch) || value.epoch < 0) return false;
    if (!Number.isSafeInteger(value.tick) || value.tick < 0) return false;
    if (!Number.isSafeInteger(value.revision) || value.revision < 0) return false;
    if (typeof value.id !== "string" || value.id.length < 1 || value.id.length > 128) return false;
    if (typeof value.kind !== "string" || value.kind.length < 1 || value.kind.length > 64) return false;
    return true;
  }

  globalThis.createRpgPeerTransport = async function ({token, sessionId, peerId, initiator = false, iceServers = [{urls: "stun:stun.l.google.com:19302"}], onMessage = null, onState = null, onError = null}) {
    if (!token || !sessionId || !peerId) throw new TypeError("Identifiants P2P manquants.");
    if (typeof RTCPeerConnection !== "function") throw new Error("WebRTC indisponible dans ce navigateur.");
    const request = (path, body) => {
      const options = {method: "POST", headers: {"Content-Type": "application/json", Authorization: "Bearer " + token}, body: JSON.stringify(body)};
      return globalThis.rpgRealtime && globalThis.rpgRealtime.request ? globalThis.rpgRealtime.request(path, options) : fetch(path, options);
    };
    const responseBody = async response => {
      const body = await response.json();
      if (!response.ok) throw new Error(body.message || body.error || "Erreur de signalisation.");
      return body;
    };
    const pc = new RTCPeerConnection({iceServers});
    const channels = {reliable: null, transient: null};
    const pendingCandidates = [];
    let closed = false;
    let pollTimer = null;
    let polling = false;
    let sendSequence = 0;
    let receiveSequence = 0;
    let epoch = 0;
    let tick = 0;
    let revision = 0;

    function notifyState() {
      if (onState) onState({connectionState: pc.connectionState, iceConnectionState: pc.iceConnectionState});
    }

    function bindChannel(channel, name) {
      channels[name] = channel;
      channel.binaryType = "arraybuffer";
      channel.addEventListener("open", notifyState);
      channel.addEventListener("close", notifyState);
      channel.addEventListener("message", event => {
        if (typeof event.data !== "string" || new TextEncoder().encode(event.data).byteLength > MAX_MESSAGE_BYTES) return;
        let envelope;
        try { envelope = JSON.parse(event.data); } catch { return; }
        if (!validateEnvelope(envelope, sessionId)) return;
        if (name === "reliable" && envelope.sequence <= receiveSequence) return;
        if (name === "reliable") receiveSequence = envelope.sequence;
        if (onMessage) onMessage(envelope, name);
      });
    }

    if (initiator) {
      bindChannel(pc.createDataChannel("rpg-reliable", {ordered: true}), "reliable");
      bindChannel(pc.createDataChannel("rpg-transient", {ordered: false, maxRetransmits: 0}), "transient");
    } else {
      pc.addEventListener("datachannel", event => {
        const channel = event.channel;
        if (channel.label === "rpg-reliable") bindChannel(channel, "reliable");
        else if (channel.label === "rpg-transient") bindChannel(channel, "transient");
        else channel.close();
      });
    }

    async function sendSignal(message) {
      await responseBody(await request("/api/p2p/signal/send", {session_id: sessionId, to_player_id: peerId, message}));
    }

    async function flushCandidates() {
      while (pendingCandidates.length && pc.remoteDescription) await pc.addIceCandidate(pendingCandidates.shift());
    }

    async function processSignal(signal) {
      if (closed || signal.session_id !== sessionId || signal.from_player_id !== peerId) return;
      const message = signal.message;
      if (message.type === "offer" && !initiator && !pc.remoteDescription) {
        await pc.setRemoteDescription(message.description);
        const answer = await pc.createAnswer();
        await pc.setLocalDescription(answer);
        await sendSignal({type: "answer", description: pc.localDescription.toJSON()});
        await flushCandidates();
      } else if (message.type === "answer" && initiator && !pc.remoteDescription) {
        await pc.setRemoteDescription(message.description);
        await flushCandidates();
      } else if (message.type === "ice") {
        if (pc.remoteDescription) await pc.addIceCandidate(message.candidate);
        else pendingCandidates.push(message.candidate);
      }
    }

    async function poll() {
      if (closed || polling) return;
      polling = true;
      try {
        const body = await responseBody(await request("/api/p2p/signal/poll", {session_id: sessionId}));
        for (const signal of body.messages || []) await processSignal(signal);
      } catch (error) {
        if (onError) onError(error);
      } finally {
        polling = false;
        if (!closed) pollTimer = setTimeout(poll, 500);
      }
    }

    pc.addEventListener("icecandidate", event => {
      if (event.candidate && !closed) sendSignal({type: "ice", candidate: event.candidate.toJSON()}).catch(error => onError && onError(error));
    });
    pc.addEventListener("connectionstatechange", notifyState);
    pc.addEventListener("iceconnectionstatechange", notifyState);

    const send = (channelName, payload, metadata = {}) => {
      const channel = channels[channelName];
      if (!channel || channel.readyState !== "open") throw new Error("Canal P2P non ouvert.");
      const envelope = {protocol: PROTOCOL_VERSION, session_id: sessionId, sequence: ++sendSequence, epoch: metadata.epoch === undefined ? epoch : metadata.epoch, tick: metadata.tick === undefined ? tick : metadata.tick, revision: metadata.revision === undefined ? revision : metadata.revision, id: metadata.id || crypto.randomUUID(), kind: metadata.kind || "data", payload};
      if (!validateEnvelope(envelope, sessionId)) throw new TypeError("Enveloppe P2P invalide.");
      const serialized = JSON.stringify(envelope);
      if (new TextEncoder().encode(serialized).byteLength > MAX_MESSAGE_BYTES) throw new RangeError("Message P2P trop volumineux.");
      channel.send(serialized);
      return envelope.sequence;
    };

    const transport = {
      peerConnection: pc,
      get connected() { return channels.reliable && channels.transient && channels.reliable.readyState === "open" && channels.transient.readyState === "open"; },
      get connectionState() { return pc.connectionState; },
      sendReliable: (payload, metadata) => send("reliable", payload, metadata),
      sendTransient: (payload, metadata) => send("transient", payload, metadata),
      setClock({epoch: nextEpoch = epoch, tick: nextTick = tick, revision: nextRevision = revision} = {}) {
        if (![nextEpoch, nextTick, nextRevision].every(value => Number.isSafeInteger(value) && value >= 0)) throw new TypeError("Horloge P2P invalide.");
        if (nextEpoch < epoch || nextEpoch === epoch && nextTick < tick || nextEpoch === epoch && nextTick === tick && nextRevision < revision) return false;
        epoch = nextEpoch; tick = nextTick; revision = nextRevision;
        return true;
      },
      async close() {
        if (closed) return;
        closed = true; clearTimeout(pollTimer);
        for (const channel of Object.values(channels)) if (channel) channel.close();
        pc.close();
      },
    };

    if (initiator) {
      const offer = await pc.createOffer();
      await pc.setLocalDescription(offer);
      await sendSignal({type: "offer", description: pc.localDescription.toJSON()});
    }
    poll();
    return transport;
  };
})();
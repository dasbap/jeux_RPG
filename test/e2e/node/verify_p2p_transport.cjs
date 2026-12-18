"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class FakeChannel {
  constructor(label) {
    this.label = label;
    this.readyState = "connecting";
    this.listeners = new Map();
    this.sent = [];
  }

  addEventListener(name, callback) {
    const listeners = this.listeners.get(name) || [];
    listeners.push(callback);
    this.listeners.set(name, listeners);
  }

  dispatch(name, event = {}) {
    for (const callback of this.listeners.get(name) || []) callback(event);
  }

  send(value) {
    assert.equal(this.readyState, "open");
    this.sent.push(value);
  }

  open() {
    this.readyState = "open";
    this.dispatch("open");
  }

  receive(value) {
    this.dispatch("message", {data: value});
  }

  close() {
    this.readyState = "closed";
    this.dispatch("close");
  }
}

class FakePeerConnection {
  constructor(configuration) {
    this.configuration = configuration;
    this.listeners = new Map();
    this.channels = [];
    this.addedCandidates = [];
    this.connectionState = "new";
    this.iceConnectionState = "new";
    this.localDescription = null;
    this.remoteDescription = null;
    this.closed = false;
    FakePeerConnection.instances.push(this);
  }

  addEventListener(name, callback) {
    const listeners = this.listeners.get(name) || [];
    listeners.push(callback);
    this.listeners.set(name, listeners);
  }

  dispatch(name, event = {}) {
    for (const callback of this.listeners.get(name) || []) callback(event);
  }

  createDataChannel(label, options) {
    const channel = new FakeChannel(label);
    channel.options = options;
    this.channels.push(channel);
    return channel;
  }

  async createOffer() {
    return {type: "offer", sdp: "offer-sdp"};
  }

  async createAnswer() {
    return {type: "answer", sdp: "answer-sdp"};
  }

  async setLocalDescription(description) {
    this.localDescription = {
      ...description,
      toJSON() {
        return {type: description.type, sdp: description.sdp};
      },
    };
  }

  async setRemoteDescription(description) {
    this.remoteDescription = description;
  }

  async addIceCandidate(candidate) {
    this.addedCandidates.push(candidate);
  }

  close() {
    this.closed = true;
    this.connectionState = "closed";
  }
}
FakePeerConnection.instances = [];

function createHarness(pollResponses = []) {
  const requests = [];
  const timers = new Map();
  const clearedTimers = [];
  const errors = [];
  const received = [];
  let timerId = 0;
  let uuid = 0;
  const context = {
    RTCPeerConnection: FakePeerConnection,
    TextEncoder,
    Promise,
    JSON,
    Number,
    Object,
    Array,
    TypeError,
    Error,
    RangeError,
    Uint8Array,
    crypto: {randomUUID: () => `message-${++uuid}`},
    setTimeout(callback, delay) {
      const id = ++timerId;
      timers.set(id, {callback, delay});
      return id;
    },
    clearTimeout(id) {
      clearedTimers.push(id);
      timers.delete(id);
    },
    fetch: async (path, options) => {
      const body = JSON.parse(options.body);
      requests.push({path, options, body});
      const result = path.endsWith("/send")
        ? {queued: true}
        : pollResponses.shift() || {messages: []};
      return {ok: true, json: async () => result};
    },
  };
  vm.createContext(context);
  vm.runInContext(
    fs.readFileSync("jeuxRPG/multiplayer/web/p2p_transport.js", "utf8"),
    context,
  );
  return {
    context,
    requests,
    timers,
    clearedTimers,
    errors,
    received,
    async create(options = {}) {
      return context.createRpgPeerTransport({
        token: "test-token",
        sessionId: "session-a",
        peerId: "player-b",
        onError: error => errors.push(error),
        onMessage: (envelope, channel) => received.push({envelope, channel}),
        ...options,
      });
    },
  };
}

function envelope(overrides = {}) {
  return {
    protocol: 1,
    session_id: "session-a",
    sequence: 1,
    epoch: 1,
    tick: 2,
    revision: 3,
    id: "remote-message-1",
    kind: "state",
    payload: {value: 42},
    ...overrides,
  };
}

async function settle() {
  await Promise.resolve();
  await Promise.resolve();
  await new Promise(resolve => setImmediate(resolve));
}

async function testInitiatorTransport() {
  FakePeerConnection.instances.length = 0;
  const harness = createHarness();
  const transport = await harness.create({initiator: true});
  const pc = FakePeerConnection.instances.at(-1);
  assert.equal(pc.configuration.iceServers[0].urls, "stun:stun.l.google.com:19302");
  assert.equal(pc.configuration.iceTransportPolicy, "all");
  assert.deepEqual(harness.requests[0].body.message, {
    type: "offer",
    description: {type: "offer", sdp: "offer-sdp"},
  });
  assert.equal(harness.requests[0].body.to_player_id, "player-b");

  const [reliable, transient] = pc.channels;
  assert.equal(reliable.options.ordered, true);
  assert.equal(transient.options.ordered, false);
  assert.equal(transient.options.maxRetransmits, 0);
  reliable.open();
  transient.open();
  assert.equal(transport.connected, true);
  assert.equal(transport.sendReliable({command: "move"}), 1);
  assert.equal(transport.sendTransient({x: 2, y: 3}), 1);
  assert.equal(JSON.parse(reliable.sent[0]).sequence, 1);
  assert.equal(JSON.parse(transient.sent[0]).sequence, 1);

  assert.equal(transport.setClock({epoch: 1, tick: 2, revision: 3}), true);
  assert.equal(transport.setClock({epoch: 1, tick: 1, revision: 3}), false);
  assert.equal(transport.setClock({epoch: 1, tick: 3, revision: 2}), false);
  assert.throws(
    () => transport.setClock({epoch: -1, tick: 2, revision: 3}),
    /Horloge P2P invalide/,
  );

  reliable.receive(JSON.stringify(envelope()));
  reliable.receive(JSON.stringify(envelope()));
  reliable.receive(JSON.stringify(envelope({sequence: 2, epoch: 0})));
  reliable.receive(JSON.stringify(envelope({sequence: 3, revision: 2})));
  reliable.receive(JSON.stringify({...envelope({sequence: 4}), extra: true}));
  reliable.receive(JSON.stringify(envelope({sequence: 5, protocol: 2})));
  reliable.receive(JSON.stringify(envelope({sequence: 6, session_id: "other-session"})));
  reliable.receive(JSON.stringify(envelope({sequence: 0})));
  reliable.receive(JSON.stringify(envelope({sequence: 8, id: ""})));
  reliable.receive(JSON.stringify(envelope({sequence: 9, kind: "x".repeat(65)})));
  const missingPayload = envelope({sequence: 10});
  delete missingPayload.payload;
  reliable.receive(JSON.stringify(missingPayload));
  reliable.receive("not-json");
  reliable.receive("x".repeat(16385));
  assert.equal(harness.received.length, 1);
  assert.equal(harness.received[0].channel, "reliable");

  assert.throws(
    () => transport.sendReliable({large: "x".repeat(17000)}),
    /trop volumineux/,
  );
  assert.throws(
    () => transport.sendReliable({}, {epoch: 0}),
    /Enveloppe P2P invalide/,
  );
  assert.equal(transport.sendReliable({command: "hold"}), 2);

  pc.dispatch("icecandidate", {
    candidate: {
      toJSON: () => ({candidate: "candidate:1", sdpMid: "0", sdpMLineIndex: 0}),
    },
  });
  await settle();
  assert(harness.requests.some(request => (
    request.path.endsWith("/send") && request.body.message.type === "ice"
  )));

  await transport.close();
  assert.equal(pc.closed, true);
  assert.equal(reliable.readyState, "closed");
  assert.equal(transport.connected, false);
  assert(harness.clearedTimers.length > 0);
}

async function testSequenceStateSurvivesReconnect() {
  FakePeerConnection.instances.length = 0;
  const harness = createHarness();
  const transport = await harness.create({
    initiator: true,
    sequenceState: {
      send: {reliable: 7, transient: 4},
      receive: {reliable: 3, transient: 2},
    },
  });
  const pc = FakePeerConnection.instances.at(-1);
  const [reliable, transient] = pc.channels;
  reliable.open();
  transient.open();
  transport.setClock({epoch: 1, tick: 2, revision: 3});
  assert.equal(transport.sendReliable({command: "resume"}), 8);
  assert.equal(transport.sendTransient({x: 1}), 5);
  reliable.receive(JSON.stringify(envelope({sequence: 3})));
  reliable.receive(JSON.stringify(envelope({sequence: 4})));
  transient.receive(JSON.stringify(envelope({sequence: 3})));
  const state = JSON.parse(JSON.stringify(transport.getSequenceState()));
  assert.deepEqual(state, {
    send: {reliable: 8, transient: 5},
    receive: {reliable: 4, transient: 3},
  });
  await transport.close();

  const resumedHarness = createHarness();
  const resumed = await resumedHarness.create({
    initiator: true,
    sequenceState: state,
  });
  const resumedChannels = FakePeerConnection.instances.at(-1).channels;
  resumedChannels[0].open();
  resumedChannels[1].open();
  assert.equal(resumed.sendReliable({command: "after-reconnect"}), 9);
  assert.equal(resumed.sendTransient({x: 2}), 6);
  assert.deepEqual(JSON.parse(JSON.stringify(resumed.getSequenceState().send)), {
    reliable: 9,
    transient: 6,
  });
  await resumed.close();

  const invalidHarness = createHarness();
  await assert.rejects(
    () => invalidHarness.create({sequenceState: {send: {reliable: -1}}}),
    /État de séquence P2P invalide/,
  );
}

async function testResponderBuffersIceUntilOffer() {
  FakePeerConnection.instances.length = 0;
  const harness = createHarness([{
    messages: [
      {
        session_id: "session-a",
        from_player_id: "player-b",
        message: {type: "ice", candidate: {candidate: "candidate:early"}},
      },
      {
        session_id: "session-a",
        from_player_id: "player-b",
        message: {type: "offer", description: {type: "offer", sdp: "remote-offer"}},
      },
      {
        session_id: "another-session",
        from_player_id: "player-b",
        message: {type: "offer", description: {type: "offer", sdp: "wrong-session"}},
      },
    ],
  }]);
  const transport = await harness.create({initiator: false});
  await settle();
  const pc = FakePeerConnection.instances.at(-1);
  assert.deepEqual(pc.remoteDescription, {type: "offer", sdp: "remote-offer"});
  assert.deepEqual(pc.addedCandidates, [{candidate: "candidate:early"}]);
  assert(harness.requests.some(request => (
    request.path.endsWith("/send") &&
    request.body.message.type === "answer" &&
    request.body.message.description.sdp === "answer-sdp"
  )));
  await transport.close();
}

async function testInvalidInitializationAndChannel() {
  FakePeerConnection.instances.length = 0;
  const harness = createHarness();
  await assert.rejects(
    () => harness.create({token: ""}),
    /Identifiants P2P manquants/,
  );
  await assert.rejects(
    () => harness.create({iceServers: {urls: "stun:invalid"}}),
    /Configuration ICE invalide/,
  );
  await assert.rejects(
    () => harness.create({iceTransportPolicy: "host"}),
    /Politique de transport ICE invalide/,
  );
  const transport = await harness.create({initiator: true});
  assert.throws(() => transport.sendReliable({command: "move"}), /Canal P2P non ouvert/);
  await transport.close();
}

(async () => {
  await testInitiatorTransport();
  await testSequenceStateSurvivesReconnect();
  await testResponderBuffersIceUntilOffer();
  await testInvalidInitializationAndChannel();
  process.stdout.write("Transport P2P : 4 scénarios validés.\n");
})().catch(error => {
  process.stderr.write((error.stack || String(error)) + "\n");
  process.exitCode = 1;
});

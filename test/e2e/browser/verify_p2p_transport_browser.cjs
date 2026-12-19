"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const http = require("node:http");
const {chromium} = require("../../../.ui-test/node_modules/playwright");

const transportSource = fs.readFileSync(
  "jeuxRPG/multiplayer/web/p2p_transport.js",
  "utf8",
);
const players = new Map([
  ["token-a", "player-a"],
  ["token-b", "player-b"],
]);
const sessions = new Set(["session-direct", "session-turn"]);
const queues = new Map();

function send(response, status, body, contentType = "application/json") {
  response.writeHead(status, {"Content-Type": contentType});
  response.end(contentType.startsWith("application/json") ? JSON.stringify(body) : body);
}

const server = http.createServer(async (request, response) => {
  if (request.method === "GET" && request.url === "/p2p_transport.js") {
    send(response, 200, transportSource, "text/javascript; charset=utf-8");
    return;
  }
  if (request.method !== "POST") {
    send(response, 404, {error: "not_found"});
    return;
  }
  const playerId = players.get(request.headers.authorization?.replace(/^Bearer /, ""));
  if (!playerId) {
    send(response, 401, {error: "unauthorized"});
    return;
  }
  let raw = "";
  for await (const chunk of request) raw += chunk;
  let body;
  try {
    body = JSON.parse(raw);
  } catch {
    send(response, 400, {error: "invalid_json"});
    return;
  }
  if (request.url === "/api/p2p/signal/send") {
    if (
      !sessions.has(body.session_id) ||
      !new Set(players.values()).has(body.to_player_id) ||
      body.to_player_id === playerId
    ) {
      send(response, 400, {error: "invalid_signal"});
      return;
    }
    const key = `${body.session_id}:${body.to_player_id}`;
    const queue = queues.get(key) || [];
    queue.push({
      session_id: body.session_id,
      from_player_id: playerId,
      message: body.message,
    });
    queues.set(key, queue);
    send(response, 202, {queued: true});
    return;
  }
  if (request.url === "/api/p2p/signal/poll") {
    if (!sessions.has(body.session_id)) {
      send(response, 400, {error: "invalid_session"});
      return;
    }
    const key = `${body.session_id}:${playerId}`;
    const messages = queues.get(key) || [];
    queues.delete(key);
    send(response, 200, {messages});
    return;
  }
  send(response, 404, {error: "not_found"});
});

async function connectionDiagnostics(page) {
  return page.evaluate(async () => {
    if (!window.transport) return {transport: "not-created"};
    const pc = window.transport.peerConnection;
    const stats = await pc.getStats();
    return {
      connectionState: pc.connectionState,
      iceConnectionState: pc.iceConnectionState,
      iceGatheringState: pc.iceGatheringState,
      errors: window.transportErrors,
      states: window.transportStates,
      candidates: [...stats.values()]
        .filter(item => item.type === "local-candidate")
        .map(item => ({type: item.candidateType, protocol: item.protocol})),
      pairs: [...stats.values()]
        .filter(item => item.type === "candidate-pair")
        .map(item => {
          const local = stats.get(item.localCandidateId);
          const remote = stats.get(item.remoteCandidateId);
          return {
            state: item.state,
            nominated: item.nominated,
            selected: item.selected,
            bytesSent: item.bytesSent || 0,
            bytesReceived: item.bytesReceived || 0,
            localCandidateType: local?.candidateType || null,
            remoteCandidateType: remote?.candidateType || null,
          };
        }),
    };
  });
}

async function createTransport(page, options, initiator, sequenceState = null) {
  await page.evaluate(async settings => {
    window.received = [];
    window.transportErrors = [];
    window.transportStates = [];
    window.transport = await window.createRpgPeerTransport({
      token: settings.initiator ? "token-a" : "token-b",
      sessionId: settings.sessionId,
      peerId: settings.initiator ? "player-b" : "player-a",
      initiator: settings.initiator,
      iceServers: settings.iceServers,
      iceTransportPolicy: settings.iceTransportPolicy,
      onMessage: (message, channel) => window.received.push({message, channel}),
      onError: error => window.transportErrors.push(String(error)),
      onState: state => window.transportStates.push(state),
      sequenceState: settings.sequenceState,
    });
  }, {...options, initiator, sequenceState});
}

async function waitConnected(page) {
  try {
    await page.waitForFunction(
      () => window.transport && window.transport.connected,
      null,
      {timeout: 30000},
    );
  } catch (error) {
    throw new Error(`${error.message}; ${JSON.stringify(await connectionDiagnostics(page))}`);
  }
}

async function waitRelayCandidate(page) {
  try {
    await page.waitForFunction(async () => {
      const stats = await window.transport.peerConnection.getStats();
      for (const pair of stats.values()) {
        if (
          pair.type !== "candidate-pair" ||
          pair.state !== "succeeded" ||
          !(pair.selected || pair.nominated)
        ) continue;
        const local = stats.get(pair.localCandidateId);
        if (local?.candidateType === "relay") return true;
      }
      return false;
    }, null, {timeout: 30000});
  } catch (error) {
    throw new Error(`${error.message}; ${JSON.stringify(await connectionDiagnostics(page))}`);
  }
}

async function runScenario(browser, origin, {sessionId, iceServers, iceTransportPolicy, relay}) {
  const firstContext = await browser.newContext();
  const secondContext = await browser.newContext();
  const first = await firstContext.newPage();
  const second = await secondContext.newPage();
  try {
    await Promise.all([first.goto(origin), second.goto(origin)]);
    await Promise.all([
      first.addScriptTag({url: `${origin}/p2p_transport.js`}),
      second.addScriptTag({url: `${origin}/p2p_transport.js`}),
    ]);
    const settings = {sessionId, iceServers, iceTransportPolicy};
    await Promise.all([
      createTransport(first, settings, true),
      createTransport(second, settings, false),
    ]);
    await Promise.all([waitConnected(first), waitConnected(second)]);
    if (relay) await Promise.all([waitRelayCandidate(first), waitRelayCandidate(second)]);
    await Promise.all([
      first.evaluate(() => window.transport.setClock({epoch: 1, tick: 1, revision: 1})),
      second.evaluate(() => window.transport.setClock({epoch: 1, tick: 1, revision: 1})),
    ]);
    const firstSequence = await first.evaluate(() => window.transport.sendReliable(
      {command: "move", direction: "north"},
      {kind: "command", id: "client-a-command-1"},
    ));
    const transientSequence = await first.evaluate(() => window.transport.sendTransient(
      {x: 4, y: 7},
      {kind: "position", id: "client-a-position-1"},
    ));
    assert.equal(firstSequence, 1);
    assert.equal(transientSequence, 1);
    await second.waitForFunction(
      () => window.received.length === 2,
      null,
      {timeout: 10000},
    );
    const messages = await second.evaluate(() => window.received);
    assert.deepEqual(
      messages.map(item => [item.channel, item.message.kind, item.message.payload]),
      [
        ["reliable", "command", {command: "move", direction: "north"}],
        ["transient", "position", {x: 4, y: 7}],
      ],
    );
    await second.evaluate(() => window.transport.sendReliable(
      {accepted: true},
      {kind: "ack", id: "client-b-ack-1"},
    ));
    await first.waitForFunction(
      () => window.received.some(item => item.message.kind === "ack"),
      null,
      {timeout: 10000},
    );
    const latencyStarted = Date.now();
    await first.evaluate(() => window.transport.sendReliable(
      {probe: true},
      {kind: "latency-probe", id: "latency-probe-1"},
    ));
    await second.waitForFunction(
      () => window.received.some(item => item.message.kind === "latency-probe"),
      null,
      {timeout: 10000},
    );
    await second.evaluate(() => window.transport.sendReliable(
      {probe: true},
      {kind: "latency-ack", id: "latency-ack-1"},
    ));
    await first.waitForFunction(
      () => window.received.some(item => item.message.kind === "latency-ack"),
      null,
      {timeout: 10000},
    );
    const roundTripMs = Math.max(1, Date.now() - latencyStarted);

    const reliableCount = 50;
    const throughputStarted = Date.now();
    await first.evaluate(count => {
      for (let index = 0; index < count; index += 1) {
        window.transport.sendReliable(
          {index},
          {kind: "throughput", id: `throughput-${index}`},
        );
      }
    }, reliableCount);
    await second.waitForFunction(
      count => window.received.filter(item => item.message.kind === "throughput").length === count,
      reliableCount,
      {timeout: 15000},
    );
    const throughputDurationMs = Math.max(1, Date.now() - throughputStarted);
    const reliableMessagesPerSecond = reliableCount * 1000 / throughputDurationMs;

    const transientCount = 50;
    await first.evaluate(count => {
      for (let index = 0; index < count; index += 1) {
        window.transport.sendTransient(
          {x: index, y: index},
          {kind: "position", id: `loss-${index}`},
        );
      }
    }, transientCount);
    await second.waitForTimeout(500);
    const transientReceived = await second.evaluate(
      () => window.received.filter(item => item.message.id?.startsWith("loss-")).length,
    );
    const transientLossRate = (transientCount - transientReceived) / transientCount;

    const beforeReconnect = await connectionDiagnostics(first);
    const sequenceStates = await Promise.all([
      first.evaluate(() => window.transport.getSequenceState()),
      second.evaluate(() => window.transport.getSequenceState()),
    ]);
    const reconnectStarted = Date.now();
    await Promise.all([
      first.evaluate(() => window.transport.close()),
      second.evaluate(() => window.transport.close()),
    ]);
    await Promise.all([
      createTransport(first, settings, true, sequenceStates[0]),
      createTransport(second, settings, false, sequenceStates[1]),
    ]);
    await Promise.all([waitConnected(first), waitConnected(second)]);
    await Promise.all([
      first.evaluate(() => window.transport.setClock({epoch: 1, tick: 1, revision: 1})),
      second.evaluate(() => window.transport.setClock({epoch: 1, tick: 1, revision: 1})),
    ]);
    if (relay) await Promise.all([waitRelayCandidate(first), waitRelayCandidate(second)]);
    const reconnectMs = Date.now() - reconnectStarted;
    const reconnectSequence = await first.evaluate(() => window.transport.sendReliable(
      {reconnected: true},
      {kind: "reconnect", id: "reconnect-1"},
    ));
    assert(reconnectSequence > sequenceStates[0].send.reliable);
    await second.waitForFunction(
      () => window.received.some(item => item.message.kind === "reconnect"),
      null,
      {timeout: 10000},
    );

    const diagnostics = await Promise.all([
      connectionDiagnostics(first),
      connectionDiagnostics(second),
    ]);
    assert.deepEqual(
      diagnostics.map(item => item.errors),
      [[], []],
    );
    assert(reliableMessagesPerSecond > 0);
    assert(transientReceived >= 0 && transientReceived <= transientCount);
    assert(reconnectMs > 0 && reconnectMs < 30000);
    if (relay) {
      assert(diagnostics.some(item => item.pairs.some(pair => pair.localCandidateType === "relay")));
    }
    return {
      roundTripMs,
      reliableMessages: reliableCount,
      reliableMessagesPerSecond: Number(reliableMessagesPerSecond.toFixed(1)),
      transientSent: transientCount,
      transientReceived,
      transientLossRate: Number(transientLossRate.toFixed(3)),
      reconnectMs,
      selectedPairs: diagnostics.map(item => item.pairs.filter(pair => pair.selected || pair.nominated)),
      beforeReconnect: beforeReconnect.pairs.filter(pair => pair.selected || pair.nominated),
    };
  } finally {
    await Promise.all([
      first.evaluate(() => window.transport?.close()).catch(() => {}),
      second.evaluate(() => window.transport?.close()).catch(() => {}),
    ]);
    await Promise.all([firstContext.close(), secondContext.close()]);
  }
}

(async () => {
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const browser = await chromium.launch({headless: true});
  try {
    const directMetrics = await runScenario(browser, origin, {
      sessionId: "session-direct",
      iceServers: [],
      iceTransportPolicy: "all",
      relay: false,
    });
    process.stdout.write(`WebRTC direct : ${JSON.stringify(directMetrics)}\n`);

    const turnUrl = process.env.P2P_TURN_URL || "turn:127.0.0.1:3478?transport=udp";
    const turnUsername = process.env.P2P_TURN_USERNAME || "rpg-ci";
    const turnCredential = process.env.P2P_TURN_CREDENTIAL || "rpg-ci-secret";
    const relayMetrics = await runScenario(browser, origin, {
      sessionId: "session-turn",
      iceServers: [{
        urls: turnUrl,
        username: turnUsername,
        credential: turnCredential,
      }],
      iceTransportPolicy: "relay",
      relay: true,
    });
    process.stdout.write(`WebRTC TURN : ${JSON.stringify(relayMetrics)}\n`);
    const report = {
      schema_version: 1,
      generated_at: new Date().toISOString(),
      scenarios: {
        direct: directMetrics,
        turn: relayMetrics,
      },
    };
    if (process.env.P2P_TRANSPORT_METRICS_OUTPUT) {
      fs.writeFileSync(
        process.env.P2P_TRANSPORT_METRICS_OUTPUT,
        JSON.stringify(report, null, 2) + "\n",
      );
    }
  } finally {
    await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
})().catch(error => {
  process.stderr.write((error.stack || String(error)) + "\n");
  server.close();
  process.exitCode = 1;
});

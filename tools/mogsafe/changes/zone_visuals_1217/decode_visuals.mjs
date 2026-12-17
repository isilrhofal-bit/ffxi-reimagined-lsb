// Reads the 0x039 (GP_SERV_COMMAND_MAPSCHEDULOR) packets after each zone-in of
// snapshots/zone_ins.json from the captures' .xicap files, and prints one JSON line per
// zone-in: evidence.jsonl. Mogsafe's tables do not hold 0x039, so this is the record of how
// evidence.jsonl was made. Used by zone_visuals_1217 and zone_visuals_all_1217; the second added
// login_state and capture_0x039, so zone_visuals_1217's evidence.jsonl has neither.
//
//   npm i @ffxi-dev/xicap@7.5.0
//   node decode_visuals.mjs <node_modules/@ffxi-dev/xicap> <dir of <capture_id>.xicap> snapshots/zone_ins.json > evidence.jsonl
//
// With "events" as first argument it reads event ends instead (../event_visuals_1217): each row of
// the snapshot is the client's first 0x05B with Mode 0 (End) of an event, and its line holds the
// 0x039 packets after it, up to the next 0x00A, the next 0x05B with Mode 0 that is not a resend
// of this one (another EventPara or UniqueNo), or EVENT_WINDOW_MS after the end, whichever comes
// first:
//   node decode_visuals.mjs events <node_modules/@ffxi-dev/xicap> <capture dir> snapshots/event_ends.json > evidence.jsonl
// 0x05B (c2s, src/map/packets/c2s/0x05b_eventend.h), with the header: 0x04 UniqueNo, 0x08 EndPara
// (the option), 0x0C ActIndex, 0x0E Mode, 0x10 EventNum, 0x12 EventPara (the event id).
//
// With "arrivals" as first argument it reads, from the captures of a zone-in snapshot (capture_id,
// idx, zone_id), the other characters who zone in near the recorder, to tell who retail sends a
// character's zone-in visuals to:
//   node decode_visuals.mjs arrivals <node_modules/@ffxi-dev/xicap> <capture dir> snapshots/zone_ins.json > arrivals.jsonl
// An arrival is another character's first 0x00D with a position (bit 0 of SendFlg; 0x04
// UniqueNo, 0x0C x, 0x14 z) in a zone of the snapshot, within ARRIVAL_YALMS of a spot where the
// recorder itself zoned in to that zone in these captures (the 0x00A's position), and more than
// PRESENT_PACKETS after the recorder's own zone-in, so not someone already standing there. Its line
// holds the 0x039s with that character as caster from ARRIVAL_WINDOW packets before to
// ARRIVAL_WINDOW after.
//
// With "doors" as first argument it reads door visits instead (../door_visuals_1217): each row of
// the snapshot is a zone visit (zone_visits: capture_id, idx, end_idx, zone_id), and its line holds,
// for the packets idx to end_idx, every change of an NPC's animation between open_door (8) and
// close_door (9) seen in 0x00E, every 0x039 whose caster is an NPC, and every talk of the
// character to an NPC (c2s 0x01A with ActionID 0, Talk):
//   node decode_visuals.mjs doors <node_modules/@ffxi-dev/xicap> <capture dir> snapshots/visits.json > evidence.jsonl
// 0x00E (src/map/packets/entity_update.cpp, GP_SERV_CHAR_NPC): 0x04 UniqueNo, 0x08 ActIndex,
// 0x0A SendFlg (bit 0 Position, bit 2 General, bit 5 Despawn), 0x0C, 0x10 and 0x14 the position
// (x, y, z in the order of npcs.yaml's at:, y the height), 0x1F server_status (the animation; sent
// with General). An NPC's position is that of its last
// update with Position; a despawn forgets its animation, so the next update starts it again.
// c2s 0x01A (src/map/packets/c2s/0x01a_action.h): 0x04 UniqueNo, 0x08 ActIndex, 0x0A ActionID.
// An NPC's id is 0x1000000 or more.
//
// With "timing" as first argument it reads, for the same kind of snapshot as doors (zone visits), when
// things happen (../visual_timing_1217): each line holds the visit's 0x00A and the client's first
// c2s 0x00C (GAMEOK) after it, every 0x039, every NPC animation change between 8 and 9 as in doors
// mode, every s2c 0x05B (WPOS, src/map/packets/s2c/0x05b_wpos.h: 0x04 x, 0x08 y, 0x0C z, 0x10
// UniqueNo, 0x16 Mode) on the character, and every jump of the character's own position: a c2s
// 0x015 (src/map/packets/c2s/0x015_pos.h: 0x04 x, 0x08 z, 0x0C y, the height last) more than
// JUMP_YALMS from the one before it. Each carries ts, the capture's time in milliseconds. After
// the 0x00C it also keeps the times the client sent anything (after_gameok.c2s) and when the server
// first sent anything (after_gameok.first_s2c), for AFTER_GAMEOK_MS:
//   node decode_visuals.mjs timing <node_modules/@ffxi-dev/xicap> <capture dir> snapshots/visits.json > evidence.jsonl
//
// Each .xicap is the download_url of its captures row: https://mogsafe.sruon.dev/c/<capture_id>.
// Packet indexes count from 0, as Mogsafe's idx and Lens's #packet= count.
// Offsets include the 4-byte packet header:
// - 0x00A (src/map/packets/s2c/0x00a_login.h): 0x04 the character's id, 0x0C x, 0x10 y,
//   0x14 z, 0x30 the zone, 0x80 LoginState (1 in a Mog House, 2 outside one).
// - 0x039 (src/map/packets/s2c/0x039_mapschedulor.h): 0x04 UniqueNoCas, 0x08 UniqueNoTar,
//   0x0C id (four characters), 0x10 ActIndexCast, 0x12 ActIndexTar.
// A zone-in's visuals are the 0x039 packets from it to the next 0x00A. capture_0x039 counts the
// 0x039 packets of the whole capture: 0 for a capture whose recorder kept none, where a zone-in
// without visuals says nothing about the server.
import { readFileSync, writeSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';

const events = process.argv[2] === 'events';
const doors = process.argv[2] === 'doors';
const arrivals = process.argv[2] === 'arrivals';
const timing = process.argv[2] === 'timing';
const [readerDir, captureDir, snapshotPath] = process.argv.slice(events || doors || arrivals || timing ? 3 : 2);
const JUMP_YALMS = 3;
// How long after the client's 0x00C the timing mode keeps when each side sent (after_gameok).
const AFTER_GAMEOK_MS = 1500;
const ARRIVAL_YALMS = 4;
const PRESENT_PACKETS = 300;
const ARRIVAL_WINDOW = 400;
const NPC_ID_MIN = 0x1000000;
const EVENT_WINDOW_MS = 15000;
const { Reader, PacketFlag } = await import(pathToFileURL(join(readerDir, 'dist/index.js')).href);

const snapshot = JSON.parse(readFileSync(snapshotPath, 'utf8'));
const col = Object.fromEntries(snapshot.columns.map((name, i) => [name, i]));
const wanted = new Map();
for (const row of snapshot.rows) {
    const id = row[col.capture_id];
    if (!wanted.has(id)) {
        wanted.set(id, new Set());
    }
    wanted.get(id).add(row[col.idx]);
}

if (arrivals) {
    const zones = new Set(snapshot.rows.map((row) => row[col.zone_id]));
    const ids = [...new Set(snapshot.rows.map((row) => row[col.capture_id]))].sort();
    const entries = new Map();
    const found = [];
    for (const captureId of ids) {
        const reader = await Reader.open(readFileSync(join(captureDir, `${captureId}.xicap`)));
        let index = -1;
        let zone = null;
        let charId = null;
        let zoneIndex = 0;
        let seen = new Set();
        let recent = [];
        const pending = [];
        for (const packet of reader) {
            index += 1;
            if ((packet.flags & PacketFlag.ClientToServer) !== 0) {
                continue;
            }

            const d = packet.data;
            const view = new DataView(d.buffer, d.byteOffset, d.byteLength);
            if (packet.opcode === 0x00A) {
                zone = view.getUint32(0x30, true);
                charId = view.getUint32(0x04, true);
                zoneIndex = index;
                seen = new Set();
                recent = [];
                if (zones.has(zone)) {
                    if (!entries.has(zone)) {
                        entries.set(zone, []);
                    }

                    entries.get(zone).push([view.getFloat32(0x0C, true), view.getFloat32(0x14, true)]);
                }

                continue;
            }

            if (!zones.has(zone)) {
                continue;
            }

            if (packet.opcode === 0x039) {
                const visual = { idx: index, id: String.fromCharCode(...d.subarray(0x0C, 0x10)), caster: view.getUint32(0x04, true), target: view.getUint32(0x08, true) };
                recent.push(visual);
                for (const arrival of pending) {
                    if (arrival.char_id === visual.caster && arrival.zone_index === zoneIndex && index - arrival.idx <= ARRIVAL_WINDOW) {
                        arrival.visuals.push(visual);
                    }
                }
            } else if (packet.opcode === 0x00D && d.byteLength >= 0x18 && (d[0x0A] & 0x01)) {
                const other = view.getUint32(0x04, true);
                if (other === charId || seen.has(other)) {
                    continue;
                }

                seen.add(other);
                pending.push({
                    capture_id: captureId,
                    idx: index,
                    zone_id: zone,
                    zone_index: zoneIndex,
                    char_id: other,
                    since_own_zone_in: index - zoneIndex,
                    x: view.getFloat32(0x0C, true),
                    z: view.getFloat32(0x14, true),
                    visuals: recent.filter((visual) => visual.caster === other && index - visual.idx <= ARRIVAL_WINDOW),
                });
            }
        }

        reader.close();
        found.push(...pending);
    }

    const lines = found
        .filter((arrival) => arrival.since_own_zone_in > PRESENT_PACKETS)
        .filter((arrival) => (entries.get(arrival.zone_id) ?? []).some(([x, z]) => Math.hypot(x - arrival.x, z - arrival.z) <= ARRIVAL_YALMS))
        .map((arrival) => JSON.stringify(arrival));
    writeSync(1, lines.join('\n') + '\n');
    process.exit(0);
}

if (timing) {
    const visits = new Map();
    for (const row of snapshot.rows) {
        const id = row[col.capture_id];
        if (!visits.has(id)) {
            visits.set(id, []);
        }
        visits.get(id).push({
            capture_id: id,
            idx: row[col.idx],
            end_idx: row[col.end_idx],
            zone_id: row[col.zone_id],
            char_id: null,
            zone_in: null,
            gameok: null,
            visuals: [],
            changes: [],
            wpos: [],
            jumps: [],
            after_gameok: null,
        });
    }

    const lines = [];
    for (const captureId of [...visits.keys()].sort()) {
        const rows = visits.get(captureId);
        const reader = await Reader.open(readFileSync(join(captureDir, `${captureId}.xicap`)));
        let index = -1;
        let charId = null;
        let animation = new Map();
        let last = null;
        const lastIndex = Math.max(...rows.map((row) => row.end_idx));
        for (const packet of reader) {
            index += 1;
            if (index > lastIndex) {
                break;
            }

            const d = packet.data;
            const view = new DataView(d.buffer, d.byteOffset, d.byteLength);
            const c2s = (packet.flags & PacketFlag.ClientToServer) !== 0;
            const ts = Math.round(packet.timestamp);
            if (!c2s && packet.opcode === 0x00A) {
                charId = view.getUint32(0x04, true);
                animation = new Map();
                last = null;
            }

            const visit = rows.find((row) => row.idx <= index && index <= row.end_idx);
            if (!visit) {
                continue;
            }

            visit.char_id = visit.char_id ?? charId;
            if (visit.after_gameok && ts - visit.gameok.ts <= AFTER_GAMEOK_MS) {
                if (c2s) {
                    visit.after_gameok.c2s.push(ts);
                } else {
                    visit.after_gameok.first_s2c = visit.after_gameok.first_s2c ?? ts;
                }
            }

            if (c2s) {
                if (packet.opcode === 0x00C && visit.zone_in && !visit.gameok) {
                    visit.gameok = { idx: index, ts };
                    visit.after_gameok = { c2s: [], first_s2c: null };
                } else if (packet.opcode === 0x015 && d.byteLength >= 0x10) {
                    const now = [view.getFloat32(0x04, true), view.getFloat32(0x0C, true), view.getFloat32(0x08, true)];
                    if (last && Math.hypot(now[0] - last[0], now[1] - last[1], now[2] - last[2]) > JUMP_YALMS) {
                        visit.jumps.push({ idx: index, ts, from: last.map((v) => Math.round(v * 1000) / 1000), to: now.map((v) => Math.round(v * 1000) / 1000) });
                    }

                    last = now;
                }

                continue;
            }

            if (packet.opcode === 0x00A && index === visit.idx) {
                visit.zone_in = { idx: index, ts };
            } else if (packet.opcode === 0x039) {
                visit.visuals.push({
                    idx: index,
                    ts,
                    id: String.fromCharCode(...d.subarray(0x0C, 0x10)),
                    caster: view.getUint32(0x04, true),
                    target: view.getUint32(0x08, true),
                });
            } else if (packet.opcode === 0x05B && d.byteLength >= 0x18 && view.getUint32(0x10, true) === charId) {
                visit.wpos.push({ idx: index, ts, x: view.getFloat32(0x04, true), y: view.getFloat32(0x08, true), z: view.getFloat32(0x0C, true), mode: d[0x16] });
            } else if (packet.opcode === 0x00E && d.byteLength >= 0x20) {
                const entity = view.getUint32(0x04, true);
                const flags = d[0x0A];
                if (entity < NPC_ID_MIN) {
                    continue;
                }

                if (flags & 0x20) {
                    animation.delete(entity);
                    continue;
                }

                if (flags & 0x04) {
                    const now = d[0x1F];
                    const before = animation.get(entity);
                    animation.set(entity, now);
                    if (before !== undefined && before !== now && [8, 9].includes(before) && [8, 9].includes(now)) {
                        visit.changes.push({ idx: index, ts, entity, from: before, to: now });
                    }
                }
            }
        }

        reader.close();
        for (const row of rows) {
            lines.push(JSON.stringify(row));
        }
    }

    writeSync(1, lines.join('\n') + '\n');
    process.exit(0);
}

if (doors) {
    const visits = new Map();
    for (const row of snapshot.rows) {
        const id = row[col.capture_id];
        if (!visits.has(id)) {
            visits.set(id, []);
        }
        visits.get(id).push({
            capture_id: id,
            idx: row[col.idx],
            end_idx: row[col.end_idx],
            zone_id: row[col.zone_id],
            char_id: null,
            changes: [],
            visuals: [],
            talks: [],
        });
    }

    const lines = [];
    for (const captureId of [...visits.keys()].sort()) {
        const rows = visits.get(captureId);
        const reader = await Reader.open(readFileSync(join(captureDir, `${captureId}.xicap`)));
        let index = -1;
        let charId = null;
        let count0x039 = 0;
        let animation = new Map();
        const position = new Map();
        const lastIndex = Math.max(...rows.map((row) => row.end_idx));
        for (const packet of reader) {
            index += 1;
            if (index > lastIndex) {
                break;
            }

            const d = packet.data;
            const view = new DataView(d.buffer, d.byteOffset, d.byteLength);
            const c2s = (packet.flags & PacketFlag.ClientToServer) !== 0;
            if (!c2s && packet.opcode === 0x00A) {
                charId = view.getUint32(0x04, true);
                animation = new Map();
            }

            if (!c2s && packet.opcode === 0x039) {
                count0x039 += 1;
            }

            const visit = rows.find((row) => row.idx <= index && index <= row.end_idx);
            if (!visit) {
                continue;
            }

            visit.char_id = visit.char_id ?? charId;
            if (c2s) {
                if (packet.opcode === 0x01A && view.getUint16(0x0A, true) === 0 && view.getUint32(0x04, true) >= NPC_ID_MIN) {
                    visit.talks.push({ idx: index, ts: Math.round(packet.timestamp), entity: view.getUint32(0x04, true), index: view.getUint16(0x08, true) });
                }

                continue;
            }

            if (packet.opcode === 0x039 && view.getUint32(0x04, true) >= NPC_ID_MIN) {
                visit.visuals.push({
                    idx: index,
                    ts: Math.round(packet.timestamp),
                    id: String.fromCharCode(...d.subarray(0x0C, 0x10)),
                    caster: view.getUint32(0x04, true),
                    target: view.getUint32(0x08, true),
                    caster_index: view.getUint16(0x10, true),
                });
            } else if (packet.opcode === 0x00E && d.byteLength >= 0x20) {
                const entity = view.getUint32(0x04, true);
                const flags = d[0x0A];
                if (entity < NPC_ID_MIN) {
                    continue;
                }

                if (flags & 0x20) {
                    animation.delete(entity);
                    continue;
                }

                if (flags & 0x01) {
                    position.set(entity, [view.getFloat32(0x0C, true), view.getFloat32(0x10, true), view.getFloat32(0x14, true)]);
                }

                if (flags & 0x04) {
                    const now = d[0x1F];
                    const before = animation.get(entity);
                    animation.set(entity, now);
                    if (before !== undefined && before !== now && [8, 9].includes(before) && [8, 9].includes(now)) {
                        const [x, y, z] = position.get(entity) ?? [null, null, null];
                        visit.changes.push({ idx: index, ts: Math.round(packet.timestamp), entity, index: view.getUint16(0x08, true), x, y, z, from: before, to: now });
                    }
                }
            }
        }

        reader.close();
        for (const row of rows) {
            row.capture_0x039 = count0x039;
            lines.push(JSON.stringify(row));
        }
    }

    writeSync(1, lines.join('\n') + '\n');
    process.exit(0);
}

for (const captureId of [...wanted.keys()].sort()) {
    const indexes = wanted.get(captureId);
    const reader = await Reader.open(readFileSync(join(captureDir, `${captureId}.xicap`)));
    let index = -1;
    let zone = null;
    let charId = null;
    let current = null;
    const found = [];
    let count0x039 = 0;
    for (const packet of reader) {
        index += 1;
        if ((packet.flags & PacketFlag.ClientToServer) !== 0) {
            if (events && packet.opcode === 0x05B) {
                const v = new DataView(packet.data.buffer, packet.data.byteOffset, packet.data.byteLength);
                const end = {
                    uid: v.getUint32(0x04, true),
                    option: v.getUint32(0x08, true),
                    actIndex: v.getUint16(0x0C, true),
                    mode: v.getUint16(0x0E, true),
                    eventId: v.getUint16(0x12, true),
                };
                if (end.mode !== 0) {
                    continue;
                }

                const resend = current && current.event_id === end.eventId && current.npc_id === end.uid;
                if (indexes.has(index)) {
                    current = {
                        capture_id: captureId,
                        idx: index,
                        ts: packet.timestamp,
                        zone_id: zone,
                        char_id: charId,
                        event_id: end.eventId,
                        option: end.option,
                        npc_id: end.uid,
                        npc_index: end.actIndex,
                        visuals: [],
                    };
                    found.push(current);
                } else if (!resend) {
                    current = null;
                }
            }

            continue;
        }

        const d = packet.data;
        const view = new DataView(d.buffer, d.byteOffset, d.byteLength);
        if (events) {
            if (packet.opcode === 0x00A) {
                zone = view.getUint32(0x30, true);
                charId = view.getUint32(0x04, true);
                current = null;
            } else if (packet.opcode === 0x039) {
                count0x039 += 1;
                if (current && packet.timestamp - current.ts <= EVENT_WINDOW_MS) {
                    current.visuals.push({
                        idx: index,
                        dt_ms: Math.round(packet.timestamp - current.ts),
                        id: String.fromCharCode(...d.subarray(0x0C, 0x10)),
                        caster: view.getUint32(0x04, true),
                        target: view.getUint32(0x08, true),
                        caster_index: view.getUint16(0x10, true),
                        target_index: view.getUint16(0x12, true),
                    });
                }
            }

            continue;
        }

        if (packet.opcode === 0x00A) {
            const prevZone = zone;
            zone = view.getUint32(0x30, true);
            current = null;
            if (indexes.has(index)) {
                current = {
                    capture_id: captureId,
                    idx: index,
                    zone_id: zone,
                    prev_zone: prevZone,
                    char_id: view.getUint32(0x04, true),
                    x: view.getFloat32(0x0C, true),
                    y: view.getFloat32(0x10, true),
                    z: view.getFloat32(0x14, true),
                    login_state: view.getUint32(0x80, true),
                    visuals: [],
                };
                found.push(current);
            }
        } else if (packet.opcode === 0x039) {
            count0x039 += 1;
            if (!current) {
                continue;
            }

            current.visuals.push({
                idx: index,
                id: String.fromCharCode(...d.subarray(0x0C, 0x10)),
                caster: view.getUint32(0x04, true),
                target: view.getUint32(0x08, true),
                caster_index: view.getUint16(0x10, true),
                target_index: view.getUint16(0x12, true),
            });
        }
    }

    reader.close();
    if (found.length !== indexes.size) {
        throw new Error(`${captureId}: ${indexes.size} rows in the snapshot, ${found.length} read at those indexes`);
    }

    for (const row of found) {
        delete row.ts;
        row.capture_0x039 = count0x039;
        console.log(JSON.stringify(row));
    }
}

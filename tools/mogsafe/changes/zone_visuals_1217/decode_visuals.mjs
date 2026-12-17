// Reads the 0x039 (GP_SERV_COMMAND_MAPSCHEDULOR) packets after each zone-in of
// snapshots/zone_ins.json from the captures' .xicap files, and prints one JSON line per
// zone-in: evidence.jsonl. Mogsafe's tables do not hold 0x039, so this is the record of how
// evidence.jsonl was made. Used by zone_visuals_1217 and zone_visuals_all_1217; the second added
// login_state and capture_0x039, so zone_visuals_1217's evidence.jsonl has neither.
//
//   npm i @ffxi-dev/xicap@7.5.0
//   node decode_visuals.mjs <node_modules/@ffxi-dev/xicap> <dir of <capture_id>.xicap> snapshots/zone_ins.json > evidence.jsonl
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
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';

const [readerDir, captureDir, snapshotPath] = process.argv.slice(2);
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

for (const captureId of [...wanted.keys()].sort()) {
    const indexes = wanted.get(captureId);
    const reader = await Reader.open(readFileSync(join(captureDir, `${captureId}.xicap`)));
    let index = -1;
    let zone = null;
    let current = null;
    const found = [];
    let count0x039 = 0;
    for (const packet of reader) {
        index += 1;
        if ((packet.flags & PacketFlag.ClientToServer) !== 0) {
            continue;
        }

        const d = packet.data;
        const view = new DataView(d.buffer, d.byteOffset, d.byteLength);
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
        throw new Error(`${captureId}: ${indexes.size} zone-ins in the snapshot, ${found.length} 0x00A read at those indexes`);
    }

    for (const row of found) {
        row.capture_0x039 = count0x039;
        console.log(JSON.stringify(row));
    }
}

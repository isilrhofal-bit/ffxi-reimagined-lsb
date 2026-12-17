// node skills.mjs <@ffxi-dev/xicap dir> <capture.xicap>: JSONL of every 0x062's fishing skill_base[48]
// (offset 0xE0, raw). skills.json holds, per capture of snapshots/casts.json, each [packet index, skill]
// where the skill changes, skill = (raw & 0x7FFF) >> 5 (bit 15 is set at the rank's cap).
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
const [readerDir, path] = process.argv.slice(2);
const { StreamReader, PacketFlag } = await import(pathToFileURL(join(readerDir, 'dist/index.js')).href);
const reader = await StreamReader.create();
const bytes = readFileSync(path);
let i = -1;
const CH = 1 << 22;
const out = [];
for (let off = 0; off < bytes.length; off += CH) {
    const c = reader.pushColumns(bytes.subarray(off, Math.min(bytes.length, off + CH)));
    let pos = 0;
    for (let n = 0; n < c.opcodes.length; n++) {
        i += 1;
        const size = c.sizes[n];
        const op = c.opcodes[n];
        const start = pos;
        pos += size;
        if ((c.flags[n] & PacketFlag.ClientToServer) !== 0) continue;
        if (op !== 0x062 || size < 0xE2) continue;
        const d = c.data.subarray(start, start + size);
        const v = new DataView(d.buffer, d.byteOffset, d.byteLength);
        out.push({ i, raw: v.getUint16(0xE0, true) });
    }
}
if (!reader.complete) process.stderr.write(`${path}: incomplete\n`);
reader.close();
process.stdout.write(out.map((o) => JSON.stringify(o)).join('\n') + '\n');

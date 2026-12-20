// Prints every s2c 0x00E with SubKind 1 or 7 (humanoid look): index, SendFlg, length, byte 0x18, bytes 0x30 on.
// Usage: node scan00e.mjs <xicap package dir> <capture file>
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
const [readerDir, file] = process.argv.slice(2);
const { Reader, PacketFlag } = await import(pathToFileURL(join(readerDir, 'dist/index.js')).href);
const reader = await Reader.open(readFileSync(file));
let idx = -1;
for (const p of reader) {
  idx++;
  if ((p.flags & PacketFlag.ClientToServer) !== 0 || p.opcode !== 0x00E) continue;
  const d = p.data;
  const sub = d[0x30] & 7;
  if (sub !== 1 && sub !== 7) continue;
  const act = d[0x08] | (d[0x09] << 8);
  const hex = Buffer.from(d.subarray(0x30)).toString('hex');
  const txt = Buffer.from(d.subarray(0x30)).toString('latin1').replace(/[^\x20-\x7e]/g, '.');
  console.log(`${idx} act=${act.toString(16)} flg=${d[0x0A].toString(16)} len=${d.length.toString(16)} hdrsize=${((d[1] & 0xfe) * 2).toString(16)} b18=${d[0x18].toString(16)} ${hex} |${txt}|`);
}
reader.close();

<template>
  <div class="range">
    <div class="keys" aria-hidden="true">
      <i v-for="k in keys" :key="k.m" :class="{ black: k.black, c: k.m % 12 === 0 }" :data-name="k.m % 12 === 0 ? k.name : null"
        :style="{ left: k.x + '%', width: k.w + '%' }"><b v-if="k.song" class="song"></b><b v-if="k.you" class="you"></b></i>
    </div>
    <p v-if="$slots.default" class="small quiet"><slot /></p>
  </div>
</template>

<script>
import { isSharpKey, midiToName } from '../lib/music';

const LOW = 36, HIGH = 84; // C2 to C6

export default {
  name: 'RangeKeys',
  props: { song: { type: Array, default: null }, you: { type: Array, default: null } }, // [lowMidi, highMidi]
  computed: {
    keys() {
      const whites = [];
      for (let m = LOW; m <= HIGH; m++) if (!isSharpKey(m)) whites.push(m);
      const w = 100 / whites.length;
      const within = (r, m) => !!r && m >= Math.round(r[0]) && m <= Math.round(r[1]);
      const out = [];
      for (let m = LOW; m <= HIGH; m++) {
        const black = isSharpKey(m);
        const before = whites.filter((x) => x < m).length;
        out.push({
          m, black, name: midiToName(m), w: black ? w * 0.6 : w, x: black ? before * w - w * 0.3 : before * w,
          song: within(this.song, m), you: within(this.you, m),
        });
      }
      return out.sort((a, b) => a.black - b.black);
    },
  },
};
</script>

<style scoped>
.range { display: grid; gap: 1.7rem; }
.keys { position: relative; height: 46px; border-block: 1px solid var(--line-strong); }
.keys i { position: absolute; top: 0; bottom: 0; border-right: 1px solid var(--line); }
.keys i.black { bottom: 40%; background: var(--bg-900); border: 1px solid var(--line-strong); border-top: 0; z-index: 1; }
.keys i.c::after { content: attr(data-name); position: absolute; top: calc(100% + 5px); left: 2px; font-style: normal; font-size: var(--t-xs); color: var(--ink-3); line-height: 1; }
.keys i.c { border-left: 1px solid var(--line-strong); }
.keys b { position: absolute; left: 1px; right: 1px; height: 6px; }
.keys i.black b { left: 0; right: 0; }
.keys .song { bottom: 9px; background: var(--gold); }
.keys .you { bottom: 1px; background: var(--voice); }
.keys i.black .song { bottom: 8px; }
.keys i.black .you { bottom: 1px; }
</style>

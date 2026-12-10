<template>
  <button class="coin" :style="{ width: size + 'px', height: size + 'px' }" :disabled="!take.has_audio || failed" @click.stop="toggle"
    :aria-label="playing ? 'Pause your recording' : 'Play your recording'" :title="take.has_audio ? '' : 'No recording was kept for this take'">
    <Icon :name="playing ? 'pause' : 'play'" :size="Math.round(size * 0.36)" />
  </button>
</template>

<script>
import Icon from './Icon.vue';
import { api } from '../lib/api';

let current = null; // only one recording plays at a time

export default {
  name: 'QuickPlay',
  components: { Icon },
  props: { take: { type: Object, required: true }, size: { type: Number, default: 58 } },
  data: () => ({ playing: false, failed: false }),
  watch: { 'take.id'() { this.drop(); } },
  deactivated() { this.drop(); },
  beforeDestroy() { this.drop(); },
  methods: {
    toggle() {
      if (this.playing) { this.audio.pause(); return; }
      if (current && current !== this) current.drop();
      current = this;
      if (!this.audio) {
        this.audio = new Audio(api.takeAudioUrl(this.take.id));
        this.audio.onplay = () => { this.playing = true; };
        this.audio.onpause = () => { this.playing = false; };
        this.audio.onerror = () => { this.playing = false; this.failed = true; };
      }
      this.audio.play().catch(() => {});
    },
    drop() {
      if (this.audio) { this.audio.pause(); this.audio = null; }
      this.playing = false;
      this.failed = false;
    },
  },
};
</script>

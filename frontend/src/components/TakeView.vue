<template>
  <div>
    <button class="btn btn-sm" @click="$emit('back')"><Icon name="back" :size="16" /> All takes</button>
    <p v-if="error" class="error-text" role="alert">{{ error }}</p>
    <template v-else-if="take">
      <header>
        <h1 class="page-title metal">{{ take.kind === 'song' ? take.song_name : 'Freestyle' }}</h1>
        <p class="quiet">{{ take.song_by ? `${take.song_by}. ` : '' }}{{ when }}</p>
      </header>
      <SongReport v-if="take.report && take.kind === 'song'" :report="report" :lyrics="take.lyrics" :can-sing="take.song_ready" back-text="All takes"
        @again="$emit('song', take.song_id)" @practice="$emit('song', take.song_id, $event)" @back="$emit('back')" @key="moveSong" />
      <FreestyleReport v-else-if="take.report" :report="report"><template #actions><button class="btn" @click="$emit('back')">All takes</button></template></FreestyleReport>
      <p v-else class="quiet plate">This take is from before Singit kept full reports, so only its score is left: {{ take.overall }}.</p>
    </template>
    <p v-else class="quiet">Opening…</p>
  </div>
</template>

<script>
import Icon from './Icon.vue';
import SongReport from './SongReport.vue';
import FreestyleReport from './FreestyleReport.vue';
import { api } from '../lib/api';
import { clock, dayName } from '../lib/progress';

export default {
  name: 'TakeView',
  components: { Icon, SongReport, FreestyleReport },
  props: { id: { type: Number, required: true } },
  data: () => ({ take: null, error: null }),
  computed: {
    report() { return { ...this.take.report, take: this.take }; },
    when() { return `${dayName(this.take.at)}, ${clock(this.take.at)}`; },
  },
  methods: {
    async moveSong(shift) {
      try { await api.setSongKey(this.take.song_id, shift); } catch (e) { this.error = e.message; return; }
      this.$emit('song', this.take.song_id);
    },
  },
  async created() {
    try { this.take = Object.freeze(await api.take(this.id)); } catch (e) { this.error = e.message; }
  },
};
</script>

<style scoped>
header { margin: 1.4rem 0 0.4rem; display: grid; gap: 0.4rem; justify-items: start; }
</style>

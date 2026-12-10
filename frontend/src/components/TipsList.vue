<template>
  <section class="report-section tips">
    <div v-for="g in groups" :key="g.kind" class="plate" :class="g.kind">
      <h2 class="heading">{{ g.name }}</h2>
      <ul>
        <li v-for="t in g.tips" :key="t.title"><h3>{{ t.title }}</h3><p class="quiet">{{ t.text }}</p></li>
      </ul>
    </div>
  </section>
</template>

<script>
export default {
  name: 'TipsList',
  props: { tips: { type: Array, default: () => [] } },
  computed: {
    groups() {
      return [['key', 'Your key'], ['fix', 'Work on this'], ['good', 'Going well'], ['info', 'Good to know']]
        .map(([kind, name]) => ({ kind, name, tips: this.tips.filter((t) => t.kind === kind) })).filter((g) => g.tips.length);
    },
  },
};
</script>

<style scoped>
.tips { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); gap: 1.3rem; align-items: start; }
ul { display: grid; gap: 1.4rem; margin-top: 1.2rem; }
li { position: relative; padding-left: 1.6rem; }
li::before { content: ''; position: absolute; left: 2px; top: 0.45rem; width: 9px; height: 9px; border: 1.5px solid var(--off); transform: rotate(45deg); }
.info li::before { border-color: var(--ink-3); }
.good li::before { background: var(--metal); border-color: var(--light); }
.key li::before { background: var(--voice); border-color: var(--light); box-shadow: 0 0 12px rgba(var(--gold-rgb), 0.8); }
.key { grid-column: 1 / -1; }
li p { margin-top: 0.25rem; }
</style>

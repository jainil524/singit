<template>
  <dl class="measures">
    <div v-for="m in items" :key="m.label">
      <dt>{{ m.label }}</dt>
      <dd>
        <span class="rule" aria-hidden="true"><i :style="{ '--at': (shown ? m.value : 0) + '%' }" :class="{ low: m.value < 55 }"></i></span>
        <span class="num">{{ m.value }}</span>
      </dd>
    </div>
  </dl>
</template>

<script>
export default {
  name: 'Measures',
  props: { items: { type: Array, required: true } }, // [{label, value 0-100}]
  data: () => ({ shown: false }),
  mounted() { requestAnimationFrame(() => requestAnimationFrame(() => { this.shown = true; })); },
};
</script>

<style scoped>
.measures { display: grid; gap: 0.5rem; max-width: 460px; }
.measures > div { display: grid; grid-template-columns: 8.5rem 1fr; align-items: center; gap: 1rem; }
dt { color: var(--ink-2); font-size: var(--t-sm); }
dd { display: grid; grid-template-columns: 1fr 2.2rem; align-items: center; gap: 0.9rem; }
.num { font-weight: 600; text-align: right; }
/* each score is a mark on a ruler from 0 to 100 */
.rule { position: relative; height: 14px; background: repeating-linear-gradient(90deg, var(--bg-500) 0 1px, transparent 1px 10%) 0 100% / calc(100% + 1px) 5px no-repeat; border-right: 1px solid var(--bg-500); }
.rule i { position: absolute; inset: 0; --c: var(--gold); }
.rule i.low { --c: var(--off); }
.rule i::before { content: ''; position: absolute; left: 0; bottom: 7px; height: 2px; width: var(--at); background: var(--c); transition: width 1.1s var(--ease) 0.25s; }
.rule i::after { content: ''; position: absolute; left: calc(var(--at) - 4px); bottom: 4px; width: 8px; height: 8px; background: var(--c); box-shadow: 0 0 10px var(--c); transform: rotate(45deg); transition: left 1.1s var(--ease) 0.25s; }
@media (max-width: 480px) { .measures > div { grid-template-columns: 7rem 1fr; } }
</style>

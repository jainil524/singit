<template>
  <div class="row">
    <div><h3>{{ name }}</h3><p class="small quiet" aria-live="polite">{{ about }}</p></div>
    <div class="do"><slot /></div>
  </div>
</template>

<script>
export default { name: 'SettingRow', props: { name: { type: String, required: true }, about: { type: String, default: '' } } };
</script>

<style scoped>
.row { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, auto); gap: 0.8rem 2.5rem; align-items: center; padding: 1.05rem 0; border-bottom: 1px solid var(--line); }
.row:last-child { border-bottom: 0; }
h3 { font-size: 1.15rem; font-weight: 550; }
p { overflow-wrap: anywhere; }
.do { display: flex; flex-wrap: wrap; gap: 0.6rem; justify-content: flex-end; align-items: center; }
@media (max-width: 720px) { .row { grid-template-columns: 1fr; } .do { justify-content: flex-start; } }
</style>

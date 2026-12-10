<template>
  <div class="tabs">
    <div class="choice" role="tablist" aria-label="Your result" @keydown.left="move(-1)" @keydown.right="move(1)">
      <button v-for="t in tabs" :key="t.id" :ref="t.id" role="tab" :aria-selected="String(value === t.id)" :tabindex="value === t.id ? 0 : -1" @click="$emit('input', t.id)">{{ t.name }}</button>
    </div>
    <slot />
  </div>
</template>

<script>
export default {
  name: 'ResultTabs',
  props: { tabs: { type: Array, required: true }, value: { type: String, required: true } },
  methods: {
    move(step) {
      const i = this.tabs.findIndex((t) => t.id === this.value);
      const next = this.tabs[(i + step + this.tabs.length) % this.tabs.length].id;
      this.$emit('input', next);
      this.$nextTick(() => this.$refs[next][0].focus());
    },
  },
};
</script>

<style scoped>
.tabs { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 0.8rem 1.5rem; padding-top: 0.8rem; }
.choice button { padding-inline: clamp(0.9rem, 2.5vw, 2rem); font-size: var(--t-lg); min-height: 52px; }
</style>

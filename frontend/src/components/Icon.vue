<template>
  <svg class="icon" :width="size" :height="size" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"
    stroke-linecap="square" aria-hidden="true" v-html="path"></svg>
</template>

<script>
const PATHS = {
  mic: '<path d="M12 3a3 3 0 0 0-3 3v5a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3z"/><path d="M6 11a6 6 0 0 0 12 0M12 17v4"/>',
  close: '<path d="M6 6l12 12M18 6L6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  stop: '<path d="M7 7h10v10H7z" fill="currentColor"/>',
  play: '<path d="M8 5.5l10 6.5-10 6.5z" fill="currentColor"/>',
  pause: '<path d="M8 6v12M16 6v12" stroke-width="4" stroke-linecap="butt"/>',
  headphones: '<path d="M4 18v-5a8 8 0 0 1 16 0v5"/><path d="M4 14h3v6H4zM17 14h3v6h-3z"/>',
  back: '<path d="M14 6l-6 6 6 6"/>',
  skip: '<path d="M6 6l7 6-7 6zM17 6v12"/>',
  up: '<path d="M6 14l6-6 6 6"/>',
  down: '<path d="M6 10l6 6 6-6"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  retry: '<path d="M19 12a7 7 0 1 1-2-5M19 4v4h-4"/>',
  trash: '<path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/>',
  upload: '<path d="M12 16V5M7.5 9L12 4.5 16.5 9M5 19h14"/>',
  download: '<path d="M12 5v11M7.5 12L12 16.5 16.5 12M5 20h14"/>',
  star: '<path d="M12 4l2.4 5.3 5.6.7-4.1 3.9 1.1 5.6-5-2.8-5 2.8 1.1-5.6L4 10l5.6-.7z"/>',
  starred: '<path d="M12 4l2.4 5.3 5.6.7-4.1 3.9 1.1 5.6-5-2.8-5 2.8 1.1-5.6L4 10l5.6-.7z" fill="currentColor"/>',
};

export default {
  name: 'Icon',
  props: { name: { type: String, required: true }, size: { type: Number, default: 20 } },
  computed: { path() { return PATHS[this.name] || ''; } },
};
</script>

<style scoped>
.icon { display: block; flex-shrink: 0; }
</style>

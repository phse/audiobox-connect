<template>
  <span ref="el" class="marquee" :class="{ 'marquee-active': overflowing }">
    <span class="marquee-inner">{{ text }}</span>
  </span>
</template>

<script>
// Same technique as https://stackoverflow.com/a/56937497: a pure-CSS
// @keyframes animation that slides the inner span by
// calc(<container width> - 100%) - the "- 100%" resolves against the
// inner span's OWN width (that's what percentages in translateX mean),
// so combined with the container's width in px this lands exactly on the
// overflow amount without ever measuring the overflow distance itself.
//
// The one thing the original snippet hardcodes that we can't is the
// container's width - our rows are responsive, not a fixed 40px - so a
// tiny bit of JS measures the container's own rendered width (via
// ResizeObserver, so it stays correct across reflows) and feeds it into
// the animation as a CSS custom property. The animation only ever runs
// when the text actually overflows; short titles render as a plain
// ellipsis-truncated, non-animated line.
export default {
  props: {
    text: { type: String, required: true },
  },
  data() {
    return {
      overflowing: false,
    };
  },
  watch: {
    text() {
      this.$nextTick(this.measure);
    },
  },
  mounted() {
    this.measure();
    this.resizeObserver = new ResizeObserver(() => this.measure());
    this.resizeObserver.observe(this.$refs.el);
  },
  beforeDestroy() {
    if (this.resizeObserver) this.resizeObserver.disconnect();
  },
  methods: {
    measure() {
      const { el } = this.$refs;
      const inner = el && el.firstElementChild;
      if (!el || !inner) return;
      // clientWidth is the element's own padding-included content width -
      // .marquee below carries no padding of its own, so this stays
      // accurate no matter how much padding a usage site's surrounding
      // layout (chapter row, track row, ...) adds around it.
      this.overflowing = inner.scrollWidth > el.clientWidth + 1;
      if (this.overflowing) {
        el.style.setProperty('--marquee-width', `${el.clientWidth}px`);
      }
    },
  },
};
</script>

<style scoped>
.marquee {
  display: block;
  overflow: hidden;
  white-space: nowrap;
  min-width: 0;
  text-overflow: ellipsis;
}
.marquee-inner {
  display: inline-block;
  white-space: nowrap;
}
.marquee-active .marquee-inner {
  animation: marquee-scroll 8s linear infinite;
}
/* 8s total, split evenly: ~2s resting at the start, ~2s sliding to the
   end, ~2s resting there, ~2s sliding back. */
@keyframes marquee-scroll {
  0%, 25% {
    transform: translateX(0);
  }
  50%, 75% {
    transform: translateX(calc(var(--marquee-width, 0px) - 100%));
  }
  100% {
    transform: translateX(0);
  }
}
</style>

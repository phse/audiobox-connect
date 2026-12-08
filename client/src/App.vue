<template>
  <div id="app">
    <UpdateBanner/>
    <UploadBanner/>
    <PlayBanner/>
    <router-view/>
  </div>
</template>

<script>
import UpdateBanner from './components/UpdateBanner.vue';
import UploadBanner from './components/UploadBanner.vue';
import PlayBanner from './components/PlayBanner.vue';
import { initUploads } from './store/uploadStore';

export default {
  components: { UpdateBanner, UploadBanner, PlayBanner },
  created() {
    initUploads();
  },
};
</script>

<style>
.bd-placeholder-img {
  font-size: 1.125rem;
  text-anchor: middle;
  -webkit-user-select: none;
  -moz-user-select: none;
  -ms-user-select: none;
  user-select: none;
}

@media (min-width: 768px) {
  .bd-placeholder-img-lg {
      font-size: 3.5rem;
  }
}
</style>

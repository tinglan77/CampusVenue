<script setup>
defineProps({
  eyebrow: {
    type: String,
    required: true,
  },
  title: {
    type: String,
    required: true,
  },
  description: {
    type: String,
    required: true,
  },
})
</script>

<template>
  <main class="auth-page">
    <section class="auth-panel">
      <aside class="auth-story">
        <RouterLink class="brand" to="/login">
          <span class="brand-mark">校</span>
          <span>校场通 CampusVenue</span>
        </RouterLink>
        <div>
          <p class="eyebrow">{{ eyebrow }}</p>
          <h1>{{ title }}</h1>
          <p class="description">{{ description }}</p>
        </div>
        <p class="story-note">让每一处校园空间，都更容易被找到和使用。</p>
      </aside>
      <section class="auth-content">
        <slot />
      </section>
    </section>
  </main>
</template>

<style scoped>
.auth-page {
  display: grid;
  min-height: 100vh;
  padding: 28px;
  place-items: center;
  background:
    radial-gradient(circle at 12% 18%, rgb(20 184 166 / 13%), transparent 28%),
    radial-gradient(circle at 88% 82%, rgb(59 130 246 / 13%), transparent 30%),
    #f3f7fb;
}

.auth-panel {
  display: grid;
  width: min(1040px, 100%);
  min-height: 650px;
  overflow: hidden;
  background: #fff;
  border: 1px solid #e4ebf4;
  border-radius: 28px;
  box-shadow: 0 28px 80px rgb(30 64 175 / 13%);
  grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
}

.auth-story {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 44px;
  color: #f8fbff;
  background:
    radial-gradient(circle at 85% 12%, rgb(125 211 252 / 24%), transparent 28%),
    linear-gradient(150deg, #102a56 0%, #174b82 62%, #0f766e 135%);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  color: #fff;
  font-weight: 700;
  text-decoration: none;
}

.brand-mark {
  display: grid;
  width: 38px;
  height: 38px;
  color: #0f3b68;
  background: #e0f2fe;
  border-radius: 11px;
  place-items: center;
}

.eyebrow {
  margin: 0 0 16px;
  color: #a5f3fc;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.14em;
}

h1 {
  max-width: 380px;
  margin: 0;
  font-size: clamp(34px, 4vw, 52px);
  line-height: 1.18;
}

.description {
  margin: 20px 0 0;
  color: #dbeafe;
  line-height: 1.8;
}

.story-note {
  margin: 0;
  color: #bfdbfe;
  font-size: 13px;
}

.auth-content {
  display: flex;
  align-items: center;
  padding: 48px clamp(28px, 6vw, 72px);
}

.auth-content :deep(.auth-form-wrap) {
  width: 100%;
}

@media (max-width: 820px) {
  .auth-page {
    padding: 16px;
  }

  .auth-panel {
    grid-template-columns: 1fr;
  }

  .auth-story {
    min-height: 220px;
    padding: 28px;
  }

  .story-note {
    display: none;
  }

  .auth-content {
    padding: 34px 26px 40px;
  }
}
</style>


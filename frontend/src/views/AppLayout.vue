<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useNotificationStore } from '@/stores/notification'

const router     = useRouter()
const route      = useRoute()
const auth       = useAuthStore()
const notifStore = useNotificationStore()

const wsId      = computed(() => route.params.wsId as string | undefined)
const menuOpen  = ref(false)

function closeMenu() { menuOpen.value = false }

function logout() {
  auth.logout()
  router.push('/login')
  closeMenu()
}
</script>

<template>
  <div class="app-shell">
    <!-- Mobile top bar -->
    <header class="mobile-header">
      <button class="hamburger" @click="menuOpen = !menuOpen" aria-label="メニュー">
        <span></span><span></span><span></span>
      </button>
      <span class="brand">TaskManager</span>
      <span class="header-spacer"></span>
    </header>

    <!-- Overlay -->
    <div v-if="menuOpen" class="overlay" @click="closeMenu"></div>

    <!-- Sidebar -->
    <nav class="sidebar" :class="{ open: menuOpen }">
      <div class="sidebar-top">
        <span class="brand">TaskManager</span>
      </div>

      <ul class="nav-list">
        <li>
          <router-link to="/" class="nav-link" exact-active-class="active" @click="closeMenu">
            🏠 ダッシュボード
          </router-link>
        </li>
        <li>
          <router-link to="/workspaces" class="nav-link" active-class="active" @click="closeMenu">
            📁 ワークスペース
          </router-link>
        </li>
        <li v-if="wsId">
          <router-link :to="`/workspaces/${wsId}`" class="nav-link" active-class="active" @click="closeMenu">
            ✅ タスク
          </router-link>
        </li>
        <li v-if="wsId">
          <router-link :to="`/workspaces/${wsId}/members`" class="nav-link" active-class="active" @click="closeMenu">
            👥 メンバー
          </router-link>
        </li>
        <li v-if="wsId">
          <router-link :to="`/workspaces/${wsId}/settings`" class="nav-link" active-class="active" @click="closeMenu">
            ⚙️ 設定
          </router-link>
        </li>
        <li>
          <router-link to="/notifications" class="nav-link" active-class="active" @click="closeMenu">
            🔔 通知
            <span v-if="notifStore.unreadCount > 0" class="badge">{{ notifStore.unreadCount }}</span>
          </router-link>
        </li>
        <li>
          <router-link to="/settings" class="nav-link" active-class="active" @click="closeMenu">
            👤 プロフィール
          </router-link>
        </li>
        <li>
          <router-link to="/help" class="nav-link" active-class="active" @click="closeMenu">
            ❓ ヘルプ
          </router-link>
        </li>
      </ul>

      <div class="sidebar-bottom">
        <span class="user-name">{{ auth.user?.displayName }}</span>
        <button class="btn-logout" @click="logout">ログアウト</button>
      </div>
    </nav>

    <!-- Main content -->
    <main class="main-content">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
  background: var(--color-background);
}

/* ── Mobile header ── */
.mobile-header {
  display: none;
  position: fixed;
  top: 0; left: 0; right: 0;
  height: 52px;
  background: #fff;
  border-bottom: 1px solid var(--color-border);
  align-items: center;
  padding: 0 1rem;
  z-index: 200;
  gap: 0.75rem;
}
.mobile-header .brand { font-size: 1rem; font-weight: 700; color: var(--accent); }
.header-spacer { flex: 1; }

.hamburger {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 5px;
  width: 28px;
  height: 28px;
  background: none;
  border: none;
  cursor: pointer;
  padding: 0;
}
.hamburger span {
  display: block;
  height: 2px;
  background: var(--color-heading);
  border-radius: 2px;
  transition: 0.2s;
}

/* ── Overlay ── */
.overlay {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.35);
  z-index: 299;
}

/* ── Sidebar ── */
.sidebar {
  width: 220px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--color-background-soft);
  border-right: 1px solid var(--color-border);
  padding: 1rem 0;
}

.sidebar-top {
  padding: 0 1rem 1rem;
  border-bottom: 1px solid var(--color-border);
}
.sidebar-top .brand { font-size: 1rem; font-weight: 700; color: var(--accent); }

.nav-list { list-style: none; padding: 0.75rem 0; margin: 0; flex: 1; }

.nav-link {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.6rem 1rem;
  color: var(--color-text);
  text-decoration: none;
  font-size: 0.875rem;
  transition: background 0.15s;
}
.nav-link:hover  { background: var(--color-background-mute); }
.nav-link.active { background: #eff4ff; color: var(--accent); font-weight: 600; }

.badge {
  margin-left: auto;
  background: var(--danger);
  color: #fff;
  font-size: 0.7rem;
  padding: 0.1rem 0.4rem;
  border-radius: 99px;
  font-weight: 700;
}

.sidebar-bottom {
  padding: 1rem;
  border-top: 1px solid var(--color-border);
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
.user-name {
  font-size: 0.8rem;
  color: var(--color-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.btn-logout {
  padding: 0.35rem 0.6rem;
  background: transparent;
  border: 1px solid var(--color-border);
  border-radius: 4px;
  font-size: 0.8rem;
  color: var(--color-text);
  cursor: pointer;
}
.btn-logout:hover { background: var(--color-background-mute); }

/* ── Main ── */
.main-content {
  flex: 1;
  min-width: 0;
  overflow: auto;
  padding: 1.5rem;
}

/* ── Mobile breakpoint ── */
@media (max-width: 767px) {
  .app-shell { display: block; }

  .mobile-header { display: flex; }

  .overlay { display: block; }

  .sidebar {
    position: fixed;
    top: 0; left: 0;
    height: 100%;
    width: 220px;
    z-index: 300;
    transform: translateX(-100%);
    transition: transform 0.25s ease;
    box-shadow: 2px 0 12px rgba(0,0,0,0.1);
  }
  .sidebar.open { transform: translateX(0); }

  .main-content {
    width: 100%;
    padding: 1rem;
    padding-top: calc(52px + 1rem);
  }
}
</style>

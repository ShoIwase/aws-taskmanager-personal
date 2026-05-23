<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useNotificationStore } from '@/stores/notification'
import CommandPalette from '@/components/CommandPalette.vue'

const router     = useRouter()
const route      = useRoute()
const auth       = useAuthStore()
const notifStore = useNotificationStore()

const wsId           = computed(() => route.params.wsId as string | undefined)
const menuOpen       = ref(false)
const paletteOpen    = ref(false)

function onGlobalKeydown(e: KeyboardEvent) {
  if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
    e.preventDefault()
    paletteOpen.value = !paletteOpen.value
  }
}
onMounted(()   => document.addEventListener('keydown', onGlobalKeydown))
onUnmounted(() => document.removeEventListener('keydown', onGlobalKeydown))

function closeMenu() { menuOpen.value = false }

// ── Swipe gesture (mobile) ─────────────────────────────────────────────────
let _swipeX = 0
let _swipeY = 0
const EDGE_ZONE  = 44   // px from left edge to start open gesture
const SWIPE_DIST = 56   // px horizontal to trigger

function onTouchStart(e: TouchEvent) {
  _swipeX = e.touches[0]?.clientX ?? 0
  _swipeY = e.touches[0]?.clientY ?? 0
}

function onTouchEnd(e: TouchEvent) {
  const dx = (e.changedTouches[0]?.clientX ?? 0) - _swipeX
  const dy = (e.changedTouches[0]?.clientY ?? 0) - _swipeY
  if (Math.abs(dy) > Math.abs(dx) * 0.8) return  // mostly vertical — ignore
  if (!menuOpen.value && dx > SWIPE_DIST && _swipeX < EDGE_ZONE) {
    menuOpen.value = true
  } else if (menuOpen.value && dx < -SWIPE_DIST) {
    menuOpen.value = false
  }
}

function logout() {
  auth.logout()
  router.push('/login')
  closeMenu()
}

const initials = computed(() => {
  const name = auth.user?.displayName ?? ''
  return name.split(/\s+/).map(w => w[0]).join('').slice(0, 2).toUpperCase() || '?'
})
</script>

<template>
  <div class="app-shell" @touchstart.passive="onTouchStart" @touchend.passive="onTouchEnd">
    <!-- Command palette -->
    <CommandPalette v-model:open="paletteOpen" />

    <!-- Mobile top bar -->
    <header class="mobile-header">
      <button class="hamburger" @click="menuOpen = !menuOpen" aria-label="メニューを開く" @keydown.stop>
        <svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <line x1="3" y1="6" x2="21" y2="6"/>
          <line x1="3" y1="12" x2="21" y2="12"/>
          <line x1="3" y1="18" x2="21" y2="18"/>
        </svg>
      </button>
      <span class="mobile-brand">TaskManager</span>
    </header>

    <!-- Overlay -->
    <Transition name="fade">
      <div v-if="menuOpen" class="overlay" @click="closeMenu"></div>
    </Transition>

    <!-- Sidebar -->
    <nav class="sidebar" :class="{ open: menuOpen }" aria-label="サイドバーナビゲーション">
      <!-- Brand -->
      <div class="sidebar-brand">
        <div class="brand-icon">TM</div>
        <span class="brand-name">TaskManager</span>
      </div>

      <!-- Search shortcut -->
      <button class="sidebar-search" @click="paletteOpen = true" aria-label="検索を開く">
        <svg width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <span class="sidebar-search-text">検索…</span>
        <kbd class="sidebar-search-kbd">⌘K</kbd>
      </button>

      <!-- Nav -->
      <div class="nav-section">
        <p class="nav-label">メイン</p>
        <ul class="nav-list">
          <li>
            <router-link to="/" class="nav-link" exact-active-class="active" @click="closeMenu">
              <span class="nav-icon">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
                  <rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>
                </svg>
              </span>
              <span>ダッシュボード</span>
            </router-link>
          </li>
          <li>
            <router-link to="/workspaces" class="nav-link" active-class="active" @click="closeMenu">
              <span class="nav-icon">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <polygon points="12 2 2 7 12 12 22 7 12 2"/>
                  <polyline points="2 17 12 22 22 17"/>
                  <polyline points="2 12 12 17 22 12"/>
                </svg>
              </span>
              <span>ワークスペース</span>
            </router-link>
          </li>
        </ul>
      </div>

      <Transition name="slide-down">
        <div v-if="wsId" class="nav-section">
          <p class="nav-label">ワークスペース</p>
          <ul class="nav-list">
            <li>
              <router-link :to="`/workspaces/${wsId}`" class="nav-link" active-class="active" @click="closeMenu">
                <span class="nav-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <polyline points="9 11 12 14 22 4"/>
                    <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
                  </svg>
                </span>
                <span>タスク</span>
              </router-link>
            </li>
            <li>
              <router-link :to="`/workspaces/${wsId}/members`" class="nav-link" active-class="active" @click="closeMenu">
                <span class="nav-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/>
                    <circle cx="9" cy="7" r="4"/>
                    <path d="M23 21v-2a4 4 0 0 0-3-3.87"/>
                    <path d="M16 3.13a4 4 0 0 1 0 7.75"/>
                  </svg>
                </span>
                <span>メンバー</span>
              </router-link>
            </li>
            <li>
              <router-link :to="`/workspaces/${wsId}/settings`" class="nav-link" active-class="active" @click="closeMenu">
                <span class="nav-icon">
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                    <line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/>
                    <line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/>
                    <line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>
                    <line x1="1" y1="14" x2="7" y2="14"/>
                    <line x1="9" y1="8" x2="15" y2="8"/>
                    <line x1="17" y1="16" x2="23" y2="16"/>
                  </svg>
                </span>
                <span>設定</span>
              </router-link>
            </li>
          </ul>
        </div>
      </Transition>

      <div class="nav-section">
        <p class="nav-label">アカウント</p>
        <ul class="nav-list">
          <li>
            <router-link to="/notifications" class="nav-link" active-class="active" @click="closeMenu">
              <span class="nav-icon">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
                  <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
                </svg>
              </span>
              <span>通知</span>
              <span v-if="notifStore.unreadCount > 0" class="badge">{{ notifStore.unreadCount }}</span>
            </router-link>
          </li>
          <li>
            <router-link to="/settings" class="nav-link" active-class="active" @click="closeMenu">
              <span class="nav-icon">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
                  <circle cx="12" cy="7" r="4"/>
                </svg>
              </span>
              <span>プロフィール</span>
            </router-link>
          </li>
          <li>
            <router-link to="/help" class="nav-link" active-class="active" @click="closeMenu">
              <span class="nav-icon">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                  <circle cx="12" cy="12" r="10"/>
                  <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/>
                  <line x1="12" y1="17" x2="12.01" y2="17"/>
                </svg>
              </span>
              <span>ヘルプ</span>
            </router-link>
          </li>
        </ul>
      </div>

      <!-- User footer -->
      <div class="sidebar-footer">
        <div class="user-row">
          <div class="user-avatar">{{ initials }}</div>
          <div class="user-info">
            <p class="user-name">{{ auth.user?.displayName ?? 'ユーザー' }}</p>
            <p class="user-email">{{ auth.user?.email ?? '' }}</p>
          </div>
        </div>
        <button class="btn-logout" @click="logout">
          <svg width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4"/>
            <polyline points="16 17 21 12 16 7"/>
            <line x1="21" y1="12" x2="9" y2="12"/>
          </svg>
          ログアウト
        </button>
      </div>
    </nav>

    <!-- Main content -->
    <main class="main-content">
      <RouterView :key="route.path" />
    </main>
  </div>
</template>

<style scoped>
.app-shell {
  display: flex;
  min-height: 100vh;
}

/* ── Mobile header ── */
.mobile-header {
  display: none;
  position: fixed;
  top: 0; left: 0; right: 0;
  height: 52px;
  background: var(--sidebar-bg);
  align-items: center;
  padding: 0 1rem;
  z-index: 200;
  gap: 0.75rem;
}
.mobile-brand {
  font-size: 0.95rem;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.01em;
}
.hamburger {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  background: rgba(255,255,255,0.08);
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
  color: #fff;
  padding: 0;
}

/* ── Overlay ── */
.overlay {
  display: none;
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.55);
  backdrop-filter: blur(2px);
  z-index: 299;
}

/* ── Sidebar ── */
.sidebar {
  width: 240px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--sidebar-bg);
  border-right: 1px solid var(--sidebar-border);
  min-height: 100vh;
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  scrollbar-width: none;
}
.sidebar::-webkit-scrollbar { display: none; }

.sidebar-brand {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  padding: 1.25rem 1rem 1rem;
  border-bottom: 1px solid var(--sidebar-border);
}
.brand-icon {
  width: 28px;
  height: 28px;
  background: var(--accent);
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.7rem;
  font-weight: 800;
  color: #fff;
  letter-spacing: 0.02em;
  flex-shrink: 0;
}
.brand-name {
  font-size: 0.9rem;
  font-weight: 700;
  color: #fff;
  letter-spacing: -0.01em;
}

/* ── Search shortcut ── */
.sidebar-search {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  margin: 0.75rem 0.625rem 0;
  padding: 0.45rem 0.625rem;
  background: rgba(255,255,255,0.05);
  border: 1px solid rgba(255,255,255,0.1);
  border-radius: var(--radius-md);
  cursor: pointer;
  color: var(--sidebar-text);
  transition: all 0.12s;
  width: calc(100% - 1.25rem);
}
.sidebar-search:hover { background: rgba(255,255,255,0.09); color: #d0d3ed; }
.sidebar-search-text { flex: 1; font-size: 0.775rem; text-align: left; }
.sidebar-search-kbd {
  font-size: 0.6rem;
  padding: 0.1rem 0.3rem;
  background: rgba(255,255,255,0.08);
  border: 1px solid rgba(255,255,255,0.15);
  border-radius: 3px;
  font-family: inherit;
  color: var(--sidebar-text);
  opacity: 0.8;
}

/* ── Nav ── */
.nav-section { padding: 1rem 0.625rem 0; }

.nav-label {
  font-size: 0.675rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--sidebar-text);
  opacity: 0.6;
  padding: 0 0.375rem 0.375rem;
}

.nav-list { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 1px; }

.nav-link {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 0.625rem;
  color: var(--sidebar-text);
  text-decoration: none;
  font-size: 0.8375rem;
  font-weight: 500;
  border-radius: var(--radius-sm);
  transition: background 0.12s, color 0.12s;
  position: relative;
}
.nav-link:hover { background: var(--sidebar-hover); color: #d0d3ed; text-decoration: none; }
.nav-link.active {
  background: var(--sidebar-active);
  color: var(--sidebar-text-active);
  font-weight: 600;
}
.nav-link.active::before {
  content: '';
  position: absolute;
  left: -0.625rem;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 60%;
  background: var(--accent);
  border-radius: 0 2px 2px 0;
}

.nav-icon {
  width: 18px;
  height: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  opacity: 0.8;
}

.badge {
  margin-left: auto;
  background: var(--accent);
  color: #fff;
  font-size: 0.65rem;
  padding: 0.1rem 0.375rem;
  border-radius: var(--radius-full);
  font-weight: 700;
  min-width: 18px;
  text-align: center;
}

/* ── User footer ── */
.sidebar-footer {
  margin-top: auto;
  border-top: 1px solid var(--sidebar-border);
  padding: 0.875rem;
  display: flex;
  flex-direction: column;
  gap: 0.625rem;
}
.user-row {
  display: flex;
  align-items: center;
  gap: 0.625rem;
}
.user-avatar {
  width: 32px;
  height: 32px;
  background: var(--accent);
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 0.7rem;
  font-weight: 700;
  color: #fff;
  flex-shrink: 0;
}
.user-info { flex: 1; min-width: 0; }
.user-name {
  font-size: 0.8rem;
  font-weight: 600;
  color: #d0d3ed;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.user-email {
  font-size: 0.7rem;
  color: var(--sidebar-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  opacity: 0.7;
}
.btn-logout {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.375rem;
  padding: 0.45rem;
  width: 100%;
  background: rgba(255,255,255,0.04);
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: var(--radius-sm);
  font-size: 0.775rem;
  color: var(--sidebar-text);
  cursor: pointer;
  transition: all 0.12s;
}
.btn-logout:hover { background: rgba(255,255,255,0.09); color: #fff; }

/* ── Main ── */
.main-content {
  flex: 1;
  min-width: 0;
  overflow: auto;
  padding: 2rem 2.5rem;
}

/* ── Transitions ── */
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

.slide-down-enter-active, .slide-down-leave-active { transition: all 0.2s ease; overflow: hidden; }
.slide-down-enter-from, .slide-down-leave-to { opacity: 0; max-height: 0; }
.slide-down-enter-to, .slide-down-leave-from { opacity: 1; max-height: 200px; }

/* ── Mobile ── */
@media (max-width: 767px) {
  .app-shell { display: block; }
  .mobile-header { display: flex; }
  .overlay { display: block; }

  .sidebar {
    position: fixed;
    top: 0; left: 0;
    height: 100%;
    width: 240px;
    z-index: 300;
    transform: translateX(-100%);
    transition: transform 0.25s ease;
    box-shadow: 4px 0 24px rgba(0,0,0,0.35);
    min-height: unset;
  }
  .sidebar.open { transform: translateX(0); }

  .main-content {
    padding: 1.25rem 1rem;
    padding-top: calc(52px + 1.25rem);
  }
}
</style>

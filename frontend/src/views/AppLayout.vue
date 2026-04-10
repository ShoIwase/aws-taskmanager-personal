<script setup lang="ts">
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useNotificationStore } from '@/stores/notification'

const router   = useRouter()
const route    = useRoute()
const auth     = useAuthStore()
const notifStore = useNotificationStore()

const wsId = computed(() => route.params.wsId as string | undefined)

function logout() {
  auth.logout()
  router.push('/login')
}
</script>

<template>
  <div class="app-shell">
    <nav class="sidebar">
      <div class="sidebar-top">
        <span class="brand">TaskManager</span>
      </div>

      <ul class="nav-list">
        <li>
          <router-link to="/" class="nav-link" exact-active-class="active">
            🏠 ダッシュボード
          </router-link>
        </li>
        <li>
          <router-link to="/workspaces" class="nav-link" active-class="active">
            📁 ワークスペース
          </router-link>
        </li>
        <li v-if="wsId">
          <router-link :to="`/workspaces/${wsId}`" class="nav-link" active-class="active">
            ✅ タスク
          </router-link>
        </li>
        <li v-if="wsId">
          <router-link :to="`/workspaces/${wsId}/members`" class="nav-link" active-class="active">
            👥 メンバー
          </router-link>
        </li>
        <li v-if="wsId">
          <router-link :to="`/workspaces/${wsId}/settings`" class="nav-link" active-class="active">
            ⚙️ 設定
          </router-link>
        </li>
        <li>
          <router-link to="/notifications" class="nav-link" active-class="active">
            🔔 通知
            <span v-if="notifStore.unreadCount > 0" class="badge">{{ notifStore.unreadCount }}</span>
          </router-link>
        </li>
      </ul>

      <div class="sidebar-bottom">
        <span class="user-name">{{ auth.user?.displayName }}</span>
        <button class="btn-logout" @click="logout">ログアウト</button>
      </div>
    </nav>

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

.brand {
  font-size: 1rem;
  font-weight: 700;
  color: #4f81ff;
}

.nav-list {
  list-style: none;
  padding: 0.75rem 0;
  margin: 0;
  flex: 1;
}

.nav-link {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 1rem;
  color: var(--color-text);
  text-decoration: none;
  font-size: 0.875rem;
  border-radius: 0;
  transition: background 0.15s;
}

.nav-link:hover { background: var(--color-background-mute); }
.nav-link.active { background: var(--color-background-mute); color: #4f81ff; font-weight: 600; }

.badge {
  margin-left: auto;
  background: #e05252;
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

.main-content {
  flex: 1;
  overflow: auto;
  padding: 1.5rem;
}
</style>

import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    // ── Public ───────────────────────────────────────────────────────────────
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { public: true },
    },
    {
      path: '/signup',
      name: 'signup',
      component: () => import('@/views/SignupView.vue'),
      meta: { public: true },
    },
    {
      path: '/forgot-password',
      name: 'forgot-password',
      component: () => import('@/views/ForgotPasswordView.vue'),
      meta: { public: true },
    },

    // ── App shell (with sidebar) ──────────────────────────────────────────────
    {
      path: '/',
      component: () => import('@/views/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/views/DashboardView.vue'),
        },
        {
          path: 'workspaces',
          name: 'workspaces',
          component: () => import('@/views/WorkspacesView.vue'),
        },
        {
          path: 'workspaces/:wsId',
          name: 'tasks',
          component: () => import('@/views/TasksView.vue'),
        },
        {
          path: 'workspaces/:wsId/tasks/:taskId',
          name: 'task-detail',
          component: () => import('@/views/TaskDetailView.vue'),
        },
        {
          path: 'workspaces/:wsId/members',
          name: 'members',
          component: () => import('@/views/MembersView.vue'),
        },
        {
          path: 'workspaces/:wsId/settings',
          name: 'workspace-settings',
          component: () => import('@/views/WorkspaceSettingsView.vue'),
        },
        {
          path: 'notifications',
          name: 'notifications',
          component: () => import('@/views/NotificationsView.vue'),
        },
        {
          path: 'settings',
          name: 'settings',
          component: () => import('@/views/SettingsView.vue'),
        },
        {
          path: 'help',
          name: 'help',
          component: () => import('@/views/HelpView.vue'),
        },
      ],
    },

    // Catch-all → dashboard
    {
      path: '/:pathMatch(.*)*',
      redirect: '/',
    },
  ],
})

// Auth guard
let _sessionInitialized = false

router.beforeEach(async (to) => {
  const authStore = useAuthStore()

  authStore.clearError()

  // Restore session from refresh token only once per app load
  if (!_sessionInitialized) {
    _sessionInitialized = true
    await authStore.restoreSession()
  }

  if (!authStore.isLoggedIn && to.meta.requiresAuth) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (authStore.isLoggedIn && to.meta.public) {
    return { name: 'dashboard' }
  }
})

export default router

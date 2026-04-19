<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import { useTaskStore } from '@/stores/task'
import { useWorkspaceStore } from '@/stores/workspace'

const props = defineProps<{ open: boolean }>()
const emit  = defineEmits<{ 'update:open': [boolean] }>()

const router    = useRouter()
const taskStore = useTaskStore()
const wsStore   = useWorkspaceStore()

const query      = ref('')
const cursor     = ref(0)
const inputRef   = ref<HTMLInputElement | null>(null)

function close() {
  emit('update:open', false)
  query.value  = ''
  cursor.value = 0
}

watch(() => props.open, (v) => {
  if (v) nextTick(() => inputRef.value?.focus())
  else { query.value = ''; cursor.value = 0 }
})

// ── Items ──────────────────────────────────────────────────────────────────────

interface PaletteItem {
  id:       string
  type:     'nav' | 'workspace' | 'task' | 'action'
  icon:     string
  label:    string
  sub?:     string
  action:   () => void
}

const NAV_ITEMS: PaletteItem[] = [
  {
    id: 'nav-dashboard', type: 'nav', icon: 'grid',
    label: 'ダッシュボード',
    action: () => { router.push('/'); close() },
  },
  {
    id: 'nav-workspaces', type: 'nav', icon: 'layers',
    label: 'ワークスペース一覧',
    action: () => { router.push('/workspaces'); close() },
  },
  {
    id: 'nav-notifications', type: 'nav', icon: 'bell',
    label: '通知',
    action: () => { router.push('/notifications'); close() },
  },
  {
    id: 'nav-settings', type: 'nav', icon: 'user',
    label: 'アカウント設定',
    action: () => { router.push('/settings'); close() },
  },
]

const filteredItems = computed<PaletteItem[]>(() => {
  const q = query.value.trim().toLowerCase()

  // Workspace items
  const wsItems: PaletteItem[] = wsStore.list.map(ws => ({
    id:     `ws-${ws.workspaceId}`,
    type:   'workspace' as const,
    icon:   'layers',
    label:  ws.name,
    sub:    'ワークスペースを開く',
    action: () => { router.push(`/workspaces/${ws.workspaceId}`); close() },
  }))

  // Task items (only when query non-empty)
  const taskItems: PaletteItem[] = q
    ? taskStore.list
        .filter(t => !t.parentId && (
          t.title.toLowerCase().includes(q) ||
          t.description?.toLowerCase().includes(q)
        ))
        .slice(0, 6)
        .map(t => ({
          id:     `task-${t.taskId}`,
          type:   'task' as const,
          icon:   'check',
          label:  t.title,
          sub:    STATUS_LABELS[t.status],
          action: () => {
            router.push(`/workspaces/${t.workspaceId}/tasks/${t.taskId}`)
            close()
          },
        }))
    : []

  const all = [...NAV_ITEMS, ...wsItems, ...taskItems]

  if (!q) return all
  return all.filter(item =>
    item.label.toLowerCase().includes(q) ||
    item.sub?.toLowerCase().includes(q)
  )
})

watch(filteredItems, () => { cursor.value = 0 })

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') { close(); return }
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    cursor.value = Math.min(cursor.value + 1, filteredItems.value.length - 1)
    scrollCursorIntoView()
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    cursor.value = Math.max(cursor.value - 1, 0)
    scrollCursorIntoView()
  } else if (e.key === 'Enter') {
    filteredItems.value[cursor.value]?.action()
  }
}

function scrollCursorIntoView() {
  nextTick(() => {
    document.querySelector('.palette-item.active')?.scrollIntoView({ block: 'nearest' })
  })
}

const STATUS_LABELS: Record<string, string> = {
  todo: '未着手', in_progress: '進行中', in_review: 'レビュー中', done: '完了', cancelled: 'キャンセル',
}

const TYPE_LABELS: Record<string, string> = {
  nav: 'ページ', workspace: 'ワークスペース', task: 'タスク', action: 'アクション',
}

// Group items for display
const groupedItems = computed(() => {
  const groups: { label: string; items: (PaletteItem & { index: number })[] }[] = []
  let globalIdx = 0

  const typeOrder: PaletteItem['type'][] = ['nav', 'workspace', 'task', 'action']
  for (const type of typeOrder) {
    const items = filteredItems.value
      .map((item, i) => ({ ...item, index: i }))
      .filter(item => item.type === type)
    if (items.length) {
      groups.push({ label: TYPE_LABELS[type] ?? type, items })
    }
  }
  void globalIdx
  return groups
})
</script>

<template>
  <Teleport to="body">
    <Transition name="palette-fade">
      <div v-if="open" class="palette-backdrop" @click.self="close" @keydown="onKeydown">
        <div class="palette-panel" role="dialog" aria-label="コマンドパレット" aria-modal="true">
          <!-- Search input -->
          <div class="palette-search">
            <svg class="search-icon" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
              <circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/>
            </svg>
            <input
              ref="inputRef"
              v-model="query"
              type="text"
              placeholder="検索、移動、アクション…"
              class="palette-input"
              @keydown="onKeydown"
            />
            <kbd class="kbd-hint">esc</kbd>
          </div>

          <!-- Results -->
          <div class="palette-results" role="listbox">
            <template v-if="filteredItems.length">
              <template v-for="group in groupedItems" :key="group.label">
                <div class="palette-group-label">{{ group.label }}</div>
                <button
                  v-for="item in group.items"
                  :key="item.id"
                  class="palette-item"
                  :class="{ active: cursor === item.index }"
                  role="option"
                  :aria-selected="cursor === item.index"
                  @click="item.action()"
                  @mousemove="cursor = item.index"
                >
                  <!-- Icon -->
                  <span class="item-icon">
                    <svg v-if="item.icon === 'grid'" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/>
                      <rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>
                    </svg>
                    <svg v-else-if="item.icon === 'layers'" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <polygon points="12 2 2 7 12 12 22 7 12 2"/>
                      <polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>
                    </svg>
                    <svg v-else-if="item.icon === 'bell'" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/>
                      <path d="M13.73 21a2 2 0 0 1-3.46 0"/>
                    </svg>
                    <svg v-else-if="item.icon === 'user'" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>
                    </svg>
                    <svg v-else width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
                      <polyline points="9 11 12 14 22 4"/>
                      <path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/>
                    </svg>
                  </span>
                  <span class="item-label">{{ item.label }}</span>
                  <span v-if="item.sub" class="item-sub">{{ item.sub }}</span>
                  <span v-if="cursor === item.index" class="item-enter-hint">
                    <kbd>↵</kbd>
                  </span>
                </button>
              </template>
            </template>
            <div v-else class="palette-empty">
              <p>「{{ query }}」に一致する結果がありません</p>
            </div>
          </div>

          <!-- Footer -->
          <div class="palette-footer">
            <span><kbd>↑↓</kbd> 移動</span>
            <span><kbd>↵</kbd> 決定</span>
            <span><kbd>esc</kbd> 閉じる</span>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.palette-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(14,17,32,0.6);
  backdrop-filter: blur(4px);
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding-top: 10vh;
  z-index: 500;
}

.palette-panel {
  width: 100%;
  max-width: 560px;
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-lg), 0 0 0 1px rgba(91,95,222,0.12);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  max-height: 70vh;
}

/* Search */
.palette-search {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.875rem 1rem;
  border-bottom: 1px solid var(--color-border);
  flex-shrink: 0;
}
.search-icon { color: var(--color-text-muted); flex-shrink: 0; }
.palette-input {
  flex: 1;
  border: none;
  background: transparent;
  font-size: 0.9375rem;
  color: var(--color-heading);
  outline: none;
  font-family: inherit;
}
.palette-input::placeholder { color: var(--color-text-muted); }
.kbd-hint {
  font-size: 0.65rem;
  padding: 0.15rem 0.35rem;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  font-family: inherit;
  flex-shrink: 0;
}

/* Results */
.palette-results {
  overflow-y: auto;
  flex: 1;
  padding: 0.375rem 0;
}

.palette-group-label {
  font-size: 0.65rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--color-text-muted);
  padding: 0.5rem 1rem 0.25rem;
}

.palette-item {
  display: flex;
  align-items: center;
  gap: 0.625rem;
  width: 100%;
  padding: 0.5rem 1rem;
  background: transparent;
  border: none;
  cursor: pointer;
  text-align: left;
  font-family: inherit;
  transition: background 0.08s;
}
.palette-item:hover,
.palette-item.active { background: var(--accent-light); }

.item-icon {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-background-mute);
  border-radius: var(--radius-sm);
  color: var(--color-text);
  flex-shrink: 0;
}
.palette-item.active .item-icon { background: rgba(91,95,222,0.15); color: var(--accent); }

.item-label {
  flex: 1;
  font-size: 0.875rem;
  font-weight: 500;
  color: var(--color-heading);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.item-sub {
  font-size: 0.75rem;
  color: var(--color-text-muted);
  white-space: nowrap;
  flex-shrink: 0;
}
.item-enter-hint { flex-shrink: 0; }
.item-enter-hint kbd {
  font-size: 0.65rem;
  padding: 0.1rem 0.3rem;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  color: var(--color-text-muted);
  font-family: inherit;
}

.palette-empty {
  padding: 2rem 1rem;
  text-align: center;
  color: var(--color-text-muted);
  font-size: 0.875rem;
}

/* Footer */
.palette-footer {
  display: flex;
  gap: 1rem;
  padding: 0.5rem 1rem;
  border-top: 1px solid var(--color-border);
  background: var(--color-background);
  flex-shrink: 0;
}
.palette-footer span {
  display: flex;
  align-items: center;
  gap: 0.25rem;
  font-size: 0.7rem;
  color: var(--color-text-muted);
}
.palette-footer kbd {
  font-size: 0.65rem;
  padding: 0.1rem 0.3rem;
  background: var(--color-background-mute);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-sm);
  font-family: inherit;
  color: var(--color-text);
}

/* Transition */
.palette-fade-enter-active,
.palette-fade-leave-active { transition: opacity 0.15s, transform 0.15s; }
.palette-fade-enter-from,
.palette-fade-leave-to { opacity: 0; transform: scale(0.97) translateY(-8px); }

@media (max-width: 640px) {
  .palette-backdrop { padding-top: 0; align-items: flex-end; }
  .palette-panel { max-height: 80vh; border-bottom-left-radius: 0; border-bottom-right-radius: 0; }
}
</style>

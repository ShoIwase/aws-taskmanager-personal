<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useWorkspaceStore } from '@/stores/workspace'
import { discordSettings as discordApi } from '@/api/client'
import type { DiscordSettings, Category, Tag } from '@/api/types'

const DISCORD_EVENTS = [
  { key: 'task_assigned',      label: 'タスクが割り当てられた' },
  { key: 'task_status_changed', label: 'ステータスが変更された' },
  { key: 'task_reminder',      label: 'タスクのリマインダー' },
  { key: 'task_due_soon',      label: '期限が近い（1日前）' },
  { key: 'task_overdue',       label: '期限超過' },
  { key: 'comment_added',      label: 'コメントが追加された' },
  { key: 'workspace_invited',  label: 'ワークスペースに招待された' },
] as const

const route  = useRoute()
const router = useRouter()
const wsId   = route.params.wsId as string
const store  = useWorkspaceStore()

// ── Workspace name/desc ────────────────────────────────────────────────────────
const wsName  = ref('')
const wsDesc  = ref('')
const wsSaving = ref(false)
const wsError  = ref('')

// ── Discord ────────────────────────────────────────────────────────────────────
const discord        = ref<DiscordSettings | null>(null)
const discordUrl     = ref('')
const discordEnabled = ref(true)
const discordEvents  = ref<string[]>([])
const discordSaving  = ref(false)
const discordError   = ref('')
const discordMsg     = ref('')
const discordTesting = ref(false)

// ── Category form ──────────────────────────────────────────────────────────────
const catName  = ref('')
const catColor = ref('#6366f1')
const catError = ref('')
const catSaving = ref(false)

// ── Tag form ──────────────────────────────────────────────────────────────────
const tagName  = ref('')
const tagColor = ref('#64748b')
const tagError = ref('')
const tagSaving = ref(false)

onMounted(async () => {
  await store.select(wsId)
  wsName.value = store.current?.name ?? ''
  wsDesc.value = store.current?.description ?? ''

  await Promise.all([
    store.fetchCategories(wsId),
    store.fetchTags(wsId),
  ])

  try {
    discord.value        = await discordApi.get(wsId)
    discordUrl.value     = discord.value.webhookUrl ?? ''
    discordEnabled.value = discord.value.enabled
    discordEvents.value  = discord.value.events ?? []
  } catch { /* admin only */ }
})

// ── Workspace update ──────────────────────────────────────────────────────────
async function saveWorkspace() {
  wsSaving.value = true
  wsError.value  = ''
  try {
    await store.update(wsId, { name: wsName.value.trim(), description: wsDesc.value.trim() })
  } catch (e: unknown) {
    wsError.value = e instanceof Error ? e.message : '保存に失敗しました'
  } finally {
    wsSaving.value = false
  }
}

// ── Discord ───────────────────────────────────────────────────────────────────
async function saveDiscord() {
  discordSaving.value = true
  discordError.value  = ''
  discordMsg.value    = ''
  try {
    await discordApi.update(wsId, {
      webhookUrl: discordUrl.value.trim() || null,
      enabled:    discordEnabled.value,
      events:     discordEvents.value,
    })
    discordMsg.value = '保存しました'
  } catch (e: unknown) {
    discordError.value = e instanceof Error ? e.message : '保存に失敗しました'
  } finally {
    discordSaving.value = false
  }
}

function toggleDiscordEvent(key: string) {
  const idx = discordEvents.value.indexOf(key)
  if (idx >= 0) {
    discordEvents.value.splice(idx, 1)
  } else {
    discordEvents.value.push(key)
  }
}

async function testDiscord() {
  discordTesting.value = true
  discordError.value   = ''
  discordMsg.value     = ''
  try {
    const res = await discordApi.test(wsId)
    discordMsg.value = res.message
  } catch (e: unknown) {
    discordError.value = e instanceof Error ? e.message : '送信に失敗しました'
  } finally {
    discordTesting.value = false
  }
}

// ── Category CRUD ─────────────────────────────────────────────────────────────
async function addCategory() {
  if (!catName.value.trim()) { catError.value = '名前を入力してください'; return }
  catSaving.value = true
  catError.value  = ''
  try {
    await store.createCategory(wsId, { name: catName.value.trim(), color: catColor.value })
    catName.value = ''
  } catch (e: unknown) {
    catError.value = e instanceof Error ? e.message : '作成に失敗しました'
  } finally {
    catSaving.value = false
  }
}

async function deleteCategory(cat: Category) {
  if (!confirm(`カテゴリ「${cat.name}」を削除しますか？`)) return
  await store.deleteCategory(wsId, cat.categoryId)
}

// ── Tag CRUD ──────────────────────────────────────────────────────────────────
async function addTag() {
  if (!tagName.value.trim()) { tagError.value = '名前を入力してください'; return }
  tagSaving.value = true
  tagError.value  = ''
  try {
    await store.createTag(wsId, { name: tagName.value.trim(), color: tagColor.value })
    tagName.value = ''
  } catch (e: unknown) {
    tagError.value = e instanceof Error ? e.message : '作成に失敗しました'
  } finally {
    tagSaving.value = false
  }
}

async function deleteTag(tag: Tag) {
  if (!confirm(`タグ「${tag.name}」を削除しますか？`)) return
  await store.deleteTag(wsId, tag.tagId)
}
</script>

<template>
  <div>
    <h1 class="page-title">ワークスペース設定</h1>

    <!-- Basic info -->
    <section class="section">
      <h2 class="section-title">基本情報</h2>
      <div class="field">
        <label>名前</label>
        <input v-model="wsName" type="text" maxlength="100" />
      </div>
      <div class="field">
        <label>説明</label>
        <textarea v-model="wsDesc" rows="2" maxlength="500" />
      </div>
      <p v-if="wsError" class="error-msg">{{ wsError }}</p>
      <button class="btn-primary" :disabled="wsSaving" @click="saveWorkspace">
        {{ wsSaving ? '保存中…' : '保存' }}
      </button>
    </section>

    <!-- Categories -->
    <section class="section">
      <h2 class="section-title">カテゴリ</h2>
      <ul class="chip-list">
        <li v-for="cat in store.catList" :key="cat.categoryId" class="chip" :style="{ borderColor: cat.color }">
          <span class="chip-dot" :style="{ background: cat.color }" />
          {{ cat.name }}
          <button class="chip-del" @click="deleteCategory(cat)">×</button>
        </li>
      </ul>
      <div class="add-row">
        <input v-model="catName" type="text" placeholder="カテゴリ名" maxlength="50" @keyup.enter="!$event.isComposing && addCategory()" @input="catError = ''" />
        <input v-model="catColor" type="color" class="color-picker" />
        <button class="btn-primary small" :disabled="catSaving" @click="addCategory">追加</button>
      </div>
      <p v-if="catError" class="error-msg">{{ catError }}</p>
    </section>

    <!-- Tags -->
    <section class="section">
      <h2 class="section-title">タグ</h2>
      <ul class="chip-list">
        <li v-for="tag in store.tagList" :key="tag.tagId" class="chip" :style="{ borderColor: tag.color }">
          <span class="chip-dot" :style="{ background: tag.color }" />
          {{ tag.name }}
          <button class="chip-del" @click="deleteTag(tag)">×</button>
        </li>
      </ul>
      <div class="add-row">
        <input v-model="tagName" type="text" placeholder="タグ名" maxlength="50" @keyup.enter="!$event.isComposing && addTag()" @input="tagError = ''" />
        <input v-model="tagColor" type="color" class="color-picker" />
        <button class="btn-primary small" :disabled="tagSaving" @click="addTag">追加</button>
      </div>
      <p v-if="tagError" class="error-msg">{{ tagError }}</p>
    </section>

    <!-- Discord webhook -->
    <section v-if="discord !== null" class="section">
      <h2 class="section-title">Discord 通知</h2>
      <div class="field">
        <label>Webhook URL</label>
        <input v-model="discordUrl" type="url" placeholder="https://discord.com/api/webhooks/..." />
      </div>
      <label class="checkbox-row">
        <input v-model="discordEnabled" type="checkbox" />
        通知を有効にする
      </label>
      <div class="field">
        <label>通知するイベント</label>
        <div class="event-checks">
          <label
            v-for="ev in DISCORD_EVENTS"
            :key="ev.key"
            class="checkbox-row"
          >
            <input
              type="checkbox"
              :value="ev.key"
              :checked="discordEvents.includes(ev.key)"
              @change="toggleDiscordEvent(ev.key)"
            />
            {{ ev.label }}
          </label>
        </div>
      </div>
      <p v-if="discordError" class="error-msg">{{ discordError }}</p>
      <p v-if="discordMsg" class="success-msg">{{ discordMsg }}</p>
      <div class="discord-actions">
        <button class="btn-primary" :disabled="discordSaving" @click="saveDiscord">
          {{ discordSaving ? '保存中…' : '保存' }}
        </button>
        <button class="btn-ghost" :disabled="discordTesting || !discordUrl" @click="testDiscord">
          {{ discordTesting ? '送信中…' : 'テスト送信' }}
        </button>
      </div>
    </section>
  </div>
</template>

<style scoped>
.page-title { font-size: 1.25rem; font-weight: 700; margin: 0 0 1.25rem; color: var(--color-heading); }

.section {
  background: var(--color-background-soft);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: 1.25rem;
  margin-bottom: 1.25rem;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.section-title { font-size: 0.95rem; font-weight: 700; margin: 0; color: var(--color-heading); }

.field { display: flex; flex-direction: column; gap: 0.25rem; }
.field label { font-size: 0.8rem; font-weight: 500; }
.field input, .field textarea {
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
  font-family: inherit;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.field input:focus, .field textarea:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(91,95,222,0.12);
}

.chip-list { list-style: none; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 0.4rem; }
.chip {
  display: flex;
  align-items: center;
  gap: 0.35rem;
  padding: 0.2rem 0.5rem;
  border-radius: var(--radius-md);
  border: 1px solid var(--color-border);
  font-size: 0.8rem;
  background: var(--color-background);
  color: var(--color-text);
}
.chip-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.chip-del {
  background: none;
  border: none;
  color: #9e9e9e;
  cursor: pointer;
  padding: 0 0.15rem;
  font-size: 0.9rem;
  line-height: 1;
}
.chip-del:hover { color: var(--danger); }

.add-row { display: flex; gap: 0.5rem; align-items: center; }
.add-row input[type="text"] {
  flex: 1;
  padding: 0.4rem 0.6rem;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-background);
  color: var(--color-text);
  font-size: 0.875rem;
  transition: border-color 0.15s, box-shadow 0.15s;
}
.add-row input[type="text"]:focus {
  outline: none;
  border-color: var(--accent);
  box-shadow: 0 0 0 3px rgba(91,95,222,0.12);
}
.color-picker { width: 36px; height: 32px; padding: 0; border: 1px solid var(--color-border); border-radius: var(--radius-md); cursor: pointer; }

.checkbox-row { display: flex; align-items: center; gap: 0.5rem; font-size: 0.875rem; cursor: pointer; }
.event-checks { display: flex; flex-direction: column; gap: 0.4rem; padding-left: 0.25rem; }
.discord-actions { display: flex; gap: 0.5rem; flex-wrap: wrap; }
.success-msg { color: var(--success); font-size: 0.8rem; margin: 0; }

.error-msg { color: var(--danger); font-size: 0.8rem; margin: 0; }

.btn-primary {
  padding: 0.45rem 0.9rem;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-size: 0.85rem;
  font-weight: 600;
  cursor: pointer;
  align-self: flex-start;
  transition: opacity 0.15s;
}
.btn-primary:hover:not(:disabled) { opacity: 0.88; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary.small { padding: 0.35rem 0.65rem; font-size: 0.8rem; }
.btn-ghost {
  padding: 0.45rem 0.9rem;
  background: transparent;
  color: var(--color-text);
  border: 1.5px solid var(--color-border);
  border-radius: var(--radius-md);
  font-size: 0.85rem;
  cursor: pointer;
  align-self: flex-start;
  transition: background 0.12s, border-color 0.12s;
}
.btn-ghost:hover:not(:disabled) { background: var(--color-background-mute); border-color: var(--accent-border, #c5c7f5); }
.btn-ghost:disabled { opacity: 0.5; cursor: not-allowed; }
</style>

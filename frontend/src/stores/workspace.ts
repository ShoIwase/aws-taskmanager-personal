import { ref } from 'vue'
import { defineStore } from 'pinia'
import { workspaces as wsApi, members as membersApi, categories as catApi, tags as tagApi } from '@/api/client'
import type {
  Workspace, WorkspaceCreateRequest, WorkspaceUpdateRequest,
  WorkspaceMember, InviteMemberRequest,
  Category, CategoryRequest,
  Tag, TagRequest,
} from '@/api/types'

export const useWorkspaceStore = defineStore('workspace', () => {
  const list       = ref<Workspace[]>([])
  const current    = ref<Workspace | null>(null)
  const memberList = ref<WorkspaceMember[]>([])
  const catList    = ref<Category[]>([])
  const tagList    = ref<Tag[]>([])
  const loading    = ref(false)
  const error      = ref<string | null>(null)

  async function fetchAll(): Promise<void> {
    loading.value = true
    error.value   = null
    try {
      const resp = await wsApi.list()
      list.value = resp.workspaces
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load workspaces'
    } finally {
      loading.value = false
    }
  }

  async function create(req: WorkspaceCreateRequest): Promise<Workspace> {
    loading.value = true
    error.value   = null
    try {
      const ws   = await wsApi.create(req)
      list.value = [ws, ...list.value]
      return ws
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to create workspace'
      throw e
    } finally {
      loading.value = false
    }
  }

  async function update(wsId: string, req: WorkspaceUpdateRequest): Promise<void> {
    const updated = await wsApi.update(wsId, req)
    list.value    = list.value.map(w => w.workspaceId === wsId ? updated : w)
    if (current.value?.workspaceId === wsId) current.value = updated
  }

  async function select(wsId: string): Promise<void> {
    const cached = list.value.find(w => w.workspaceId === wsId)
    if (cached) { current.value = cached; return }
    loading.value = true
    try {
      current.value = await wsApi.get(wsId)
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load workspace'
    } finally {
      loading.value = false
    }
  }

  async function remove(wsId: string): Promise<void> {
    await wsApi.delete(wsId)
    list.value = list.value.filter(w => w.workspaceId !== wsId)
    if (current.value?.workspaceId === wsId) current.value = null
  }

  // ── Members ───────────────────────────────────────────────────────────────
  async function fetchMembers(wsId: string): Promise<void> {
    const resp    = await membersApi.list(wsId)
    memberList.value = resp.members
  }

  async function inviteMember(wsId: string, req: InviteMemberRequest): Promise<void> {
    await membersApi.invite(wsId, req)
    await fetchMembers(wsId)
  }

  async function updateMemberRole(wsId: string, memberId: string, role: 'admin' | 'member' | 'viewer'): Promise<void> {
    await membersApi.updateRole(wsId, memberId, { role })
    memberList.value = memberList.value.map(m =>
      m.userId === memberId ? { ...m, role } : m,
    )
  }

  async function removeMember(wsId: string, memberId: string): Promise<void> {
    await membersApi.remove(wsId, memberId)
    memberList.value = memberList.value.filter(m => m.userId !== memberId)
  }

  // ── Categories ────────────────────────────────────────────────────────────
  async function fetchCategories(wsId: string): Promise<void> {
    const resp  = await catApi.list(wsId)
    catList.value = resp.categories
  }

  async function createCategory(wsId: string, req: CategoryRequest): Promise<void> {
    const cat   = await catApi.create(wsId, req)
    catList.value = [...catList.value, cat]
  }

  async function updateCategory(wsId: string, catId: string, req: CategoryRequest): Promise<void> {
    const updated = await catApi.update(wsId, catId, req)
    catList.value = catList.value.map(c => c.categoryId === catId ? updated : c)
  }

  async function deleteCategory(wsId: string, catId: string): Promise<void> {
    await catApi.delete(wsId, catId)
    catList.value = catList.value.filter(c => c.categoryId !== catId)
  }

  // ── Tags ──────────────────────────────────────────────────────────────────
  async function fetchTags(wsId: string): Promise<void> {
    const resp  = await tagApi.list(wsId)
    tagList.value = resp.tags
  }

  async function createTag(wsId: string, req: TagRequest): Promise<void> {
    const tag   = await tagApi.create(wsId, req)
    tagList.value = [...tagList.value, tag]
  }

  async function updateTag(wsId: string, tagId: string, req: TagRequest): Promise<void> {
    const updated = await tagApi.update(wsId, tagId, req)
    tagList.value = tagList.value.map(t => t.tagId === tagId ? updated : t)
  }

  async function deleteTag(wsId: string, tagId: string): Promise<void> {
    await tagApi.delete(wsId, tagId)
    tagList.value = tagList.value.filter(t => t.tagId !== tagId)
  }

  return {
    list, current, memberList, catList, tagList, loading, error,
    fetchAll, create, update, select, remove,
    fetchMembers, inviteMember, updateMemberRole, removeMember,
    fetchCategories, createCategory, updateCategory, deleteCategory,
    fetchTags, createTag, updateTag, deleteTag,
  }
})

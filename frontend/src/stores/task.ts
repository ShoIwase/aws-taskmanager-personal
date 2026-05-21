import { ref } from 'vue'
import { defineStore } from 'pinia'
import { tasks as tasksApi } from '@/api/client'
import type { Task, TaskCreateRequest, TaskUpdateRequest, TaskListParams, WsEvent } from '@/api/types'

export const useTaskStore = defineStore('task', () => {
  const list    = ref<Task[]>([])
  const loading = ref(false)
  const error   = ref<string | null>(null)
  const total   = ref(0)

  async function fetchAll(wsId: string, params?: TaskListParams): Promise<void> {
    loading.value = true
    error.value   = null
    try {
      const resp  = await tasksApi.list(wsId, params)
      list.value  = resp.tasks
      total.value = resp.total
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : 'Failed to load tasks'
    } finally {
      loading.value = false
    }
  }

  async function create(wsId: string, req: TaskCreateRequest): Promise<Task> {
    const task = await tasksApi.create(wsId, req)
    if (!list.value.find(t => t.taskId === task.taskId)) {
      list.value = [task, ...list.value]
    }
    return task
  }

  async function update(wsId: string, taskId: string, req: TaskUpdateRequest): Promise<Task> {
    const updated = await tasksApi.update(wsId, taskId, req)
    list.value    = list.value.map(t => t.taskId === taskId ? updated : t)
    return updated
  }

  async function remove(wsId: string, taskId: string): Promise<void> {
    await tasksApi.delete(wsId, taskId)
    list.value = list.value.filter(t => t.taskId !== taskId)
  }

  // Called by WebSocket events to apply real-time updates without a network request
  function applyWsEvent(evt: WsEvent): void {
    if (evt.event === 'task_created' && evt.task) {
      if (!list.value.find(t => t.taskId === evt.task!.taskId)) {
        list.value = [evt.task, ...list.value]
      }
    } else if (evt.event === 'task_updated' && evt.task) {
      list.value = list.value.map(t => t.taskId === evt.task!.taskId ? evt.task! : t)
    } else if (evt.event === 'task_deleted' && evt.taskId) {
      list.value = list.value.filter(t => t.taskId !== evt.taskId)
    }
  }

  return { list, loading, error, total, fetchAll, create, update, remove, applyWsEvent }
})

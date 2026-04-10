/**
 * WebSocket composable
 *
 * - Connects with the Cognito access token as a query parameter.
 * - Auto-reconnects with exponential back-off on unexpected close.
 * - Delegates incoming events to the task store.
 */
import { ref, onUnmounted } from 'vue'
import { getAccessToken } from '@/api/client'
import { useTaskStore } from '@/stores/task'
import type { WsEvent } from '@/api/types'

const WS_ENDPOINT = import.meta.env.VITE_WS_ENDPOINT as string

const MAX_RETRIES   = 6
const BASE_DELAY_MS = 1_000
const MAX_DELAY_MS  = 32_000

export function useWebSocket(workspaceId: string) {
  const connected = ref(false)
  const taskStore = useTaskStore()

  let ws:              WebSocket | null = null
  let retries          = 0
  let retryTimeout:    ReturnType<typeof setTimeout> | null = null
  let intentionalClose = false

  function connect() {
    if (!WS_ENDPOINT) return
    const token = getAccessToken()
    if (!token) return

    ws = new WebSocket(`${WS_ENDPOINT}?token=${encodeURIComponent(token)}`)

    ws.onopen = () => {
      connected.value = true
      retries         = 0
      ws!.send(JSON.stringify({ action: 'subscribe', workspaceId }))
    }

    ws.onmessage = (event: MessageEvent) => {
      try {
        const data: WsEvent = JSON.parse(event.data as string)
        taskStore.applyWsEvent(data)
      } catch {
        // Ignore malformed messages
      }
    }

    ws.onclose = () => {
      connected.value = false
      ws              = null
      if (!intentionalClose && retries < MAX_RETRIES) {
        const delay = Math.min(BASE_DELAY_MS * 2 ** retries, MAX_DELAY_MS)
        retries++
        retryTimeout = setTimeout(connect, delay)
      }
    }

    ws.onerror = () => {
      // onclose will fire next and handle reconnect
    }
  }

  function disconnect() {
    intentionalClose = true
    if (retryTimeout) { clearTimeout(retryTimeout); retryTimeout = null }
    ws?.close()
    ws = null
    connected.value = false
  }

  onUnmounted(disconnect)

  return { connected, connect, disconnect }
}

import { afterEach, vi } from 'vitest'

const values = new Map<string, string>()
const storage: Storage = {
  get length() {
    return values.size
  },
  clear: () => values.clear(),
  getItem: (key: string) => values.get(key) ?? null,
  key: (index: number) => Array.from(values.keys())[index] ?? null,
  removeItem: (key: string) => values.delete(key),
  setItem: (key: string, value: string) => values.set(key, value),
}

vi.stubGlobal('localStorage', storage)

afterEach(() => {
  vi.restoreAllMocks()
  storage.clear()
})

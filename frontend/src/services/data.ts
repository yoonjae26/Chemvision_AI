import { api } from './api'
import type { Element, MoleculeSummary, Reaction, Structure } from '../types'

// Reference datasets are static: fetch once per session and share.
const cache = new Map<string, Promise<unknown>>()
function once<T>(key: string, fn: () => Promise<T>): Promise<T> {
  if (!cache.has(key)) cache.set(key, fn().catch((e) => { cache.delete(key); throw e }))
  return cache.get(key) as Promise<T>
}

export const getElements = () => once('elements', () => api<{ items: Element[] }>('/elements?limit=200').then((r) => r.items))
export const getElement = (z: number) => once(`el-${z}`, () => api<Element>(`/elements/${z}`))
export const getMolecules = () => once('molecules', () => api<{ items: MoleculeSummary[] }>('/molecules').then((r) => r.items))
export const getStructure = (id: string) => once(`st-${id}`, () => api<Structure>(`/molecules/${id}/structure`))
export const getReactions = () => once('reactions', () => api<{ items: Reaction[] }>('/reactions').then((r) => r.items))

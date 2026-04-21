import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import client from './client'
import type {
  ExceptionListResponse, ExceptionDetail, ErrorRateResponse,
  StatsResponse, WSPListResponse, ChainVerifyResponse, LoginResponse,
} from './types'

// ─── Auth ────────────────────────────────────────────────────────────────────
export function useLogin() {
  return useMutation({
    mutationFn: (data: { username: string; password: string }) =>
      client.post<LoginResponse>('/auth/login', data).then(r => r.data),
  })
}

// ─── Exceptions ──────────────────────────────────────────────────────────────
export function useExceptions(params?: {
  state?: string; severity?: string; class_id?: number; page?: number
}) {
  return useQuery({
    queryKey: ['exceptions', params],
    queryFn: () => client.get<ExceptionListResponse>('/exceptions', { params }).then(r => r.data),
    refetchInterval: 10_000,
  })
}

export function useException(id: string) {
  return useQuery({
    queryKey: ['exception', id],
    queryFn: () => client.get<ExceptionDetail>(`/exceptions/${id}`).then(r => r.data),
    refetchInterval: 5_000,
  })
}

export function useApprove(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (notes?: string) =>
      client.post(`/exceptions/${id}/approve`, { notes }).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['exception', id] }); qc.invalidateQueries({ queryKey: ['exceptions'] }) },
  })
}

export function useReject(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (reason: string) =>
      client.post(`/exceptions/${id}/reject`, { reason }).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['exception', id] }); qc.invalidateQueries({ queryKey: ['exceptions'] }) },
  })
}

export function useEscalate(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (notes?: string) =>
      client.post(`/exceptions/${id}/escalate`, { notes }).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['exception', id] }); qc.invalidateQueries({ queryKey: ['exceptions'] }) },
  })
}

export function useOverride(id: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (data: { correction: Record<string, unknown>; justification: string }) =>
      client.post(`/exceptions/${id}/override`, data).then(r => r.data),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['exception', id] }); qc.invalidateQueries({ queryKey: ['exceptions'] }) },
  })
}

// ─── Dashboard ───────────────────────────────────────────────────────────────
export function useErrorRate() {
  return useQuery({
    queryKey: ['error-rate'],
    queryFn: () => client.get<ErrorRateResponse>('/dashboard/error-rate').then(r => r.data),
    refetchInterval: 30_000,
  })
}

export function useStats() {
  return useQuery({
    queryKey: ['stats'],
    queryFn: () => client.get<StatsResponse>('/dashboard/stats').then(r => r.data),
    refetchInterval: 15_000,
  })
}

export function useHeatmap(month?: string) {
  return useQuery({
    queryKey: ['heatmap', month],
    queryFn: () => client.get('/dashboard/heatmap', { params: month ? { month } : {} }).then(r => r.data),
  })
}

// ─── WSP ─────────────────────────────────────────────────────────────────────
export function useWSPRecords(page = 1) {
  return useQuery({
    queryKey: ['wsp', page],
    queryFn: () => client.get<WSPListResponse>('/wsp', { params: { page } }).then(r => r.data),
  })
}

export function useChainVerify() {
  return useQuery({
    queryKey: ['wsp-chain'],
    queryFn: () => client.get<ChainVerifyResponse>('/wsp/chain-verify').then(r => r.data),
  })
}

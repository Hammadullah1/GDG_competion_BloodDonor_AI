import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  CalendarDays,
  CheckCircle2,
  Droplets,
  PhoneCall,
  PhoneOutgoing,
  Play,
  Plus,
  RefreshCw,
  Users,
  X,
} from 'lucide-react'

const BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-']

const OUTCOME_STYLES = {
  booked: 'bg-emerald-50 text-[#059669] border-emerald-200',
  declined: 'bg-slate-100 text-slate-700 border-slate-200',
  no_answer: 'bg-amber-50 text-[#D97706] border-amber-200',
  ineligible: 'bg-rose-50 text-[#E11D48] border-rose-200',
  reschedule: 'bg-sky-50 text-sky-700 border-sky-200',
  in_progress: 'bg-rose-50 text-[#BE123C] border-rose-200 animate-pulse',
}

function formatShortDate(isoDate) {
  if (!isoDate) return ''
  const d = new Date(`${isoDate}T00:00:00`)
  return d.toLocaleDateString('en-PK', { day: '2-digit', month: 'short' })
}

function formatTime(isoStr) {
  if (!isoStr) return ''
  const d = new Date(isoStr)
  if (Number.isNaN(d.getTime())) return isoStr
  return d.toLocaleTimeString('en-PK', { hour: '2-digit', minute: '2-digit' })
}

function daysBetween(isoDate) {
  if (!isoDate) return null
  const d = new Date(`${isoDate.slice(0, 10)}T00:00:00`)
  const now = new Date()
  now.setHours(0, 0, 0, 0)
  return Math.floor((now - d) / (1000 * 60 * 60 * 24))
}

export default function App() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [activeTab, setActiveTab] = useState('calendar')
  const [runningPlan, setRunningPlan] = useState(false)
  const [toast, setToast] = useState('')
  const [expandedCallId, setExpandedCallId] = useState(null)

  // Test call modal state
  const [showTestModal, setShowTestModal] = useState(false)
  const [testPhone, setTestPhone] = useState('+92')
  const [testGroup, setTestGroup] = useState('O-')
  const [testSubmitting, setTestSubmitting] = useState(false)

  // Add donor modal state
  const [showDonorModal, setShowDonorModal] = useState(false)
  const [newDonor, setNewDonor] = useState({
    name: '',
    phone: '+92',
    blood_group: 'O-',
    city: 'Karachi',
  })

  const showNotice = (msg) => {
    setToast(msg)
    setTimeout(() => setToast(''), 4500)
  }

  const fetchDashboard = useCallback(async () => {
    try {
      const res = await fetch('/api/dashboard')
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const json = await res.json()
      setData(json)
      setError('')
    } catch (err) {
      setError(err.message || 'Failed to load dashboard')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchDashboard()
    const timer = setInterval(fetchDashboard, 3000)
    return () => clearInterval(timer)
  }, [fetchDashboard])

  const handleRunPlan = async () => {
    setRunningPlan(true)
    try {
      const res = await fetch('/api/dashboard/run-plan', { method: 'POST' })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      showNotice("Plan run started — outbound Urdu calls will appear in the Live Call Feed.")
      setTimeout(fetchDashboard, 1000)
    } catch (err) {
      showNotice(`Failed to start plan: ${err.message}`)
    } finally {
      setRunningPlan(false)
    }
  }

  const handleTestCall = async (e) => {
    e.preventDefault()
    setTestSubmitting(true)
    try {
      const params = new URLSearchParams({ phone: testPhone, blood_group: testGroup })
      const res = await fetch(`/calls/test?${params.toString()}`, { method: 'POST' })
      const json = await res.json()
      if (!res.ok) throw new Error(json.detail || `HTTP ${res.status}`)
      setShowTestModal(false)
      showNotice(`Test Urdu call placed to ${testPhone} (${json.call_id})`)
      fetchDashboard()
    } catch (err) {
      showNotice(`Test call failed: ${err.message}`)
    } finally {
      setTestSubmitting(false)
    }
  }

  const handleAddDonor = async (e) => {
    e.preventDefault()
    try {
      const res = await fetch('/api/donors', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...newDonor, consent: true }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      setShowDonorModal(false)
      setNewDonor({ name: '', phone: '+92', blood_group: 'O-', city: 'Karachi' })
      showNotice('Donor saved to Firestore.')
      fetchDashboard()
    } catch (err) {
      showNotice(`Failed to save donor: ${err.message}`)
    }
  }

  const kpis = useMemo(() => {
    const cells = data?.calendar?.cells || []
    const totalNeeded = cells.reduce((acc, c) => acc + (c.needed || 0), 0)
    const totalShort = cells.reduce((acc, c) => acc + (c.short || 0), 0)
    const calls = data?.calls || []
    const bookedSlots = (data?.slots || []).filter((s) => s.status === 'booked' || s.status === 'done').length
    return {
      totalNeeded,
      totalShort,
      callsPlaced: calls.length,
      bookedSlots,
    }
  }, [data])

  const cellMap = useMemo(() => {
    const map = new Map()
    for (const cell of data?.calendar?.cells || []) {
      map.set(`${cell.date}__${cell.blood_group}`, cell)
    }
    return map
  }, [data])

  const dates = data?.calendar?.dates || []
  const calls = data?.calls || []
  const children = data?.children || []
  const donors = data?.donors || []

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-[#0F172A]">
      {/* Top Header */}
      <header className="sticky top-0 z-30 border-b border-[#E2E8F0] bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#BE123C] text-white shadow-sm">
              <Droplets className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="font-display text-lg font-bold tracking-tight text-[#0F172A]">
                  BloodBank AI
                </h1>
                <span className="hidden rounded-full border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-0.5 text-xs font-semibold text-[#475569] sm:inline-flex">
                  {data?.centre_name || 'Fatimid Thalassemia Centre'}
                </span>
              </div>
              <div className="flex items-center gap-2 text-xs text-[#475569]">
                <span className="inline-flex items-center gap-1.5 font-medium text-[#059669]">
                  <span className="h-2 w-2 rounded-full bg-[#059669] animate-pulse" />
                  Live Polling (3s)
                </span>
                <span>·</span>
                <span>14-Day Forecast &amp; Urdu Voice Agent</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setShowTestModal(true)}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#E2E8F0] bg-white px-3 py-2 text-sm font-medium text-[#0F172A] transition hover:bg-[#F1F5F9]"
            >
              <PhoneOutgoing className="h-4 w-4 text-[#475569]" />
              <span className="hidden sm:inline">Test Urdu Call</span>
              <span className="sm:hidden">Test Call</span>
            </button>
            <button
              onClick={handleRunPlan}
              disabled={runningPlan}
              className="inline-flex items-center gap-2 rounded-md bg-[#BE123C] px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-[#95002A] disabled:opacity-60"
            >
              {runningPlan ? (
                <RefreshCw className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4 fill-current" />
              )}
              <span>Run today&apos;s plan</span>
            </button>
          </div>
        </div>
      </header>

      {/* Toast */}
      {toast && (
        <div className="mx-auto mt-3 max-w-7xl px-4 sm:px-6">
          <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-[#059669]">
            <span>{toast}</span>
            <button onClick={() => setToast('')} className="ml-4 text-emerald-700 hover:text-emerald-900">
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      {/* Main Container */}
      <main className="mx-auto max-w-7xl px-4 py-5 sm:px-6">
        {error && (
          <div className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-[#E11D48]">
            Dashboard sync warning: {error}
          </div>
        )}

        {/* KPI Row */}
        <section className="grid grid-cols-2 gap-3 sm:gap-5 lg:grid-cols-4">
          <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
            <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-[#475569]">
              <span>14-Day Units Needed</span>
              <CalendarDays className="h-4 w-4 text-[#64748B]" />
            </div>
            <p className="mt-2 font-display text-2xl font-bold tabular-nums text-[#0F172A] sm:text-3xl">
              {loading ? '—' : kpis.totalNeeded}
            </p>
            <p className="mt-1 text-xs text-[#475569]">Across {children.length} registered children</p>
          </div>

          <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
            <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-[#475569]">
              <span>Critical Gaps</span>
              <AlertTriangle className="h-4 w-4 text-[#E11D48]" />
            </div>
            <p className="mt-2 font-display text-2xl font-bold tabular-nums text-[#E11D48] sm:text-3xl">
              {loading ? '—' : kpis.totalShort}
            </p>
            <p className="mt-1 text-xs text-[#475569]">Unfilled units in next 14 days</p>
          </div>

          <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
            <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-[#475569]">
              <span>Calls Placed</span>
              <PhoneCall className="h-4 w-4 text-[#64748B]" />
            </div>
            <p className="mt-2 font-display text-2xl font-bold tabular-nums text-[#0F172A] sm:text-3xl">
              {loading ? '—' : kpis.callsPlaced}
            </p>
            <p className="mt-1 text-xs text-[#475569]">Urdu AI voice outreach</p>
          </div>

          <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
            <div className="flex items-center justify-between text-xs font-semibold uppercase tracking-wide text-[#475569]">
              <span>Slots Booked</span>
              <CheckCircle2 className="h-4 w-4 text-[#059669]" />
            </div>
            <p className="mt-2 font-display text-2xl font-bold tabular-nums text-[#059669] sm:text-3xl">
              {loading ? '—' : kpis.bookedSlots}
            </p>
            <p className="mt-1 text-xs text-[#475569]">Confirmed donor appointments</p>
          </div>
        </section>

        {/* Navigation Tabs */}
        <div className="mt-6 flex items-center justify-between border-b border-[#E2E8F0]">
          <nav className="-mb-px flex gap-6 overflow-x-auto">
            {[
              { id: 'calendar', label: 'Shortage Calendar', icon: CalendarDays },
              { id: 'calls', label: `Live Call Feed (${calls.length})`, icon: Activity },
              { id: 'people', label: `Children & Donors (${children.length}/${donors.length})`, icon: Users },
            ].map((tab) => {
              const Icon = tab.icon
              const isActive = activeTab === tab.id
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex shrink-0 items-center gap-2 border-b-2 pb-3 pt-1 text-sm font-semibold transition ${
                    isActive
                      ? 'border-[#BE123C] text-[#BE123C]'
                      : 'border-transparent text-[#475569] hover:text-[#0F172A]'
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  {tab.label}
                </button>
              )
            })}
          </nav>
        </div>

        {/* Tab 1: Shortage Calendar (65%) + Live Call Feed (35%) */}
        {activeTab === 'calendar' && (
          <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-12">
            {/* Calendar Matrix */}
            <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5 lg:col-span-8">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-display text-base font-semibold text-[#0F172A]">
                    14-Day Blood Supply Calendar
                  </h2>
                  <p className="text-xs text-[#475569]">
                    Units needed vs. confirmed donor slots across all 8 blood groups
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs font-medium">
                  <span className="inline-flex items-center gap-1.5 text-[#059669]">
                    <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" /> Fulfilled
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[#D97706]">
                    <span className="h-2.5 w-2.5 rounded-sm bg-amber-500" /> Partial
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[#E11D48]">
                    <span className="h-2.5 w-2.5 rounded-sm bg-rose-500" /> Shortage
                  </span>
                </div>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-center text-xs tabular-nums">
                  <thead>
                    <tr className="border-b border-[#E2E8F0] bg-[#F8FAFC] text-[#475569]">
                      <th className="sticky left-0 z-10 bg-[#F8FAFC] px-2.5 py-2 text-left font-semibold uppercase">
                        Group
                      </th>
                      {dates.map((d) => (
                        <th key={d} className="min-w-[54px] px-1.5 py-2 font-semibold">
                          {formatShortDate(d)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E2E8F0]">
                    {BLOOD_GROUPS.map((bg) => (
                      <tr key={bg} className="hover:bg-[#F8FAFC]">
                        <td className="sticky left-0 z-10 bg-white px-2.5 py-2 text-left font-bold text-[#0F172A]">
                          {bg}
                        </td>
                        {dates.map((d) => {
                          const cell = cellMap.get(`${d}__${bg}`)
                          if (!cell || cell.needed === 0) {
                            return (
                              <td key={d} className="p-1">
                                <div className="rounded py-1.5 text-slate-300">·</div>
                              </td>
                            )
                          }
                          const style =
                            cell.status === 'green'
                              ? 'bg-emerald-50 text-[#059669] border border-emerald-200'
                              : cell.status === 'amber'
                              ? 'bg-amber-50 text-[#D97706] border border-amber-200'
                              : 'bg-rose-50 text-[#E11D48] border border-rose-200 font-bold'
                          return (
                            <td key={d} className="p-1">
                              <div
                                title={`${bg} on ${d}: ${cell.booked}/${cell.needed} units`}
                                className={`rounded py-1.5 ${style}`}
                              >
                                {cell.short > 0 ? `-${cell.short}` : `✓${cell.booked}`}
                              </div>
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Live Call Feed Sidebar */}
            <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5 lg:col-span-4">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-display text-base font-semibold text-[#0F172A]">
                  Live Call Feed
                </h2>
                <button
                  onClick={() => setActiveTab('calls')}
                  className="text-xs font-semibold text-[#BE123C] hover:underline"
                >
                  View all
                </button>
              </div>
              {calls.length === 0 ? (
                <div className="rounded-lg border border-dashed border-[#E2E8F0] p-6 text-center text-xs text-[#475569]">
                  No calls placed yet. Click <strong>Run today&apos;s plan</strong> or{' '}
                  <strong>Test Urdu Call</strong> to start.
                </div>
              ) : (
                <div className="space-y-3">
                  {calls.slice(0, 6).map((call) => (
                    <div
                      key={call.id}
                      className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-semibold text-[#0F172A]">
                              {call.donor_name || call.donor_id}
                            </span>
                            {call.blood_group && (
                              <span className="rounded bg-white px-1.5 py-0.5 text-[11px] font-bold text-[#BE123C] border border-[#E2E8F0]">
                                {call.blood_group}
                              </span>
                            )}
                          </div>
                          <p className="text-[11px] text-[#475569] tabular-nums">
                            {formatTime(call.started_at)} · {call.duration_s || 0}s
                          </p>
                        </div>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold capitalize ${
                            OUTCOME_STYLES[call.outcome] || 'bg-slate-100 text-slate-700'
                          }`}
                        >
                          {call.outcome?.replace('_', ' ')}
                        </span>
                      </div>
                      {call.transcript && (
                        <p className="mt-2 line-clamp-2 text-xs text-[#475569]">
                          {call.transcript}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Tab 2: Full Live Call Feed */}
        {activeTab === 'calls' && (
          <div className="mt-5 rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
            <h2 className="mb-4 font-display text-base font-semibold text-[#0F172A]">
              Urdu AI Voice Call Logs &amp; Transcripts
            </h2>
            {calls.length === 0 ? (
              <p className="py-8 text-center text-sm text-[#475569]">
                No outbound calls recorded yet.
              </p>
            ) : (
              <div className="space-y-3">
                {calls.map((call) => {
                  const isOpen = expandedCallId === call.id
                  return (
                    <div key={call.id} className="rounded-lg border border-[#E2E8F0] p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5">
                          <span className="font-semibold text-[#0F172A]">
                            {call.donor_name || call.donor_id}
                          </span>
                          {call.blood_group && (
                            <span className="rounded border border-[#E2E8F0] bg-[#F8FAFC] px-2 py-0.5 text-xs font-bold text-[#BE123C]">
                              {call.blood_group}
                            </span>
                          )}
                          <span className="text-xs text-[#475569] tabular-nums">
                            {formatTime(call.started_at)} · {call.duration_s || 0}s
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <span
                            className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold capitalize ${
                              OUTCOME_STYLES[call.outcome] || 'bg-slate-100 text-slate-700'
                            }`}
                          >
                            {call.outcome?.replace('_', ' ')}
                          </span>
                          <button
                            onClick={() => setExpandedCallId(isOpen ? null : call.id)}
                            className="text-xs font-semibold text-[#BE123C] hover:underline"
                          >
                            {isOpen ? 'Hide transcript' : 'Read transcript'}
                          </button>
                        </div>
                      </div>
                      {call.summary && (
                        <p className="mt-1.5 text-xs text-[#475569]">
                          <strong>Summary:</strong> {call.summary}
                        </p>
                      )}
                      {isOpen && (
                        <pre className="mt-3 whitespace-pre-wrap rounded-md border border-[#E2E8F0] bg-[#F8FAFC] p-3 font-sans text-xs leading-relaxed text-[#0F172A]">
                          {call.transcript || 'No transcript recorded.'}
                        </pre>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        )}

        {/* Tab 3: Children & Donors */}
        {activeTab === 'people' && (
          <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2">
            {/* Children Table */}
            <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
              <h2 className="mb-3 font-display text-base font-semibold text-[#0F172A]">
                Thalassemia Children ({children.length})
              </h2>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs tabular-nums">
                  <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] uppercase text-[#475569]">
                    <tr>
                      <th className="px-3 py-2.5">Name</th>
                      <th className="px-3 py-2.5">Group</th>
                      <th className="px-3 py-2.5">Next Transfusion</th>
                      <th className="px-3 py-2.5">Units</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E2E8F0]">
                    {children.map((c) => (
                      <tr key={c.id} className="hover:bg-[#F8FAFC]">
                        <td className="px-3 py-2 font-medium text-[#0F172A]">{c.name}</td>
                        <td className="px-3 py-2 font-bold text-[#BE123C]">{c.blood_group}</td>
                        <td className="px-3 py-2 text-[#475569]">{c.next_transfusion}</td>
                        <td className="px-3 py-2 font-semibold">{c.units_needed}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Donors Table */}
            <div className="rounded-lg border border-[#E2E8F0] bg-white p-4 sm:p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="font-display text-base font-semibold text-[#0F172A]">
                  Opt-In Donors ({donors.length})
                </h2>
                <button
                  onClick={() => setShowDonorModal(true)}
                  className="inline-flex items-center gap-1 rounded-md border border-[#E2E8F0] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#0F172A] hover:bg-[#F1F5F9]"
                >
                  <Plus className="h-3.5 w-3.5" /> Add Donor
                </button>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs tabular-nums">
                  <thead className="border-b border-[#E2E8F0] bg-[#F8FAFC] uppercase text-[#475569]">
                    <tr>
                      <th className="px-3 py-2.5">Name</th>
                      <th className="px-3 py-2.5">Group</th>
                      <th className="px-3 py-2.5">Last Donation</th>
                      <th className="px-3 py-2.5">Yes/Called</th>
                      <th className="px-3 py-2.5">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E2E8F0]">
                    {donors.map((d) => {
                      const days = daysBetween(d.last_donation)
                      const eligible = d.consent && (days === null || days >= 90)
                      return (
                        <tr key={d.id} className="hover:bg-[#F8FAFC]">
                          <td className="px-3 py-2">
                            <div className="font-medium text-[#0F172A]">{d.name}</div>
                            <div className="text-[11px] text-[#475569]">{d.phone}</div>
                          </td>
                          <td className="px-3 py-2 font-bold text-[#BE123C]">{d.blood_group}</td>
                          <td className="px-3 py-2 text-[#475569]">
                            {days === null ? 'Never' : `${days}d ago`}
                          </td>
                          <td className="px-3 py-2 text-[#475569]">
                            {d.times_said_yes || 0}/{d.times_called || 0}
                          </td>
                          <td className="px-3 py-2">
                            <span
                              className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                                eligible
                                  ? 'bg-emerald-50 text-[#059669]'
                                  : 'bg-slate-100 text-slate-600'
                              }`}
                            >
                              {eligible ? 'Eligible' : 'Cooldown'}
                            </span>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Test Call Modal */}
      {showTestModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-md rounded-lg border border-[#E2E8F0] bg-white p-5 shadow-lg">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="font-display text-base font-semibold">Place Test Urdu Call</h3>
              <button onClick={() => setShowTestModal(false)} className="text-[#475569]">
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleTestCall} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-[#475569]">
                  Verified Phone Number (E.164)
                </label>
                <input
                  type="text"
                  required
                  value={testPhone}
                  onChange={(e) => setTestPhone(e.target.value)}
                  placeholder="+923001234567"
                  className="mt-1 w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm focus:border-[#BE123C] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-[#475569]">Blood Group</label>
                <select
                  value={testGroup}
                  onChange={(e) => setTestGroup(e.target.value)}
                  className="mt-1 w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm focus:border-[#BE123C] focus:outline-none"
                >
                  {BLOOD_GROUPS.map((bg) => (
                    <option key={bg} value={bg}>
                      {bg}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowTestModal(false)}
                  className="rounded-md border border-[#E2E8F0] px-3 py-2 text-sm font-medium text-[#475569]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={testSubmitting}
                  className="rounded-md bg-[#BE123C] px-4 py-2 text-sm font-semibold text-white hover:bg-[#95002A] disabled:opacity-60"
                >
                  {testSubmitting ? 'Calling...' : 'Call Now'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add Donor Modal */}
      {showDonorModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="w-full max-w-md rounded-lg border border-[#E2E8F0] bg-white p-5 shadow-lg">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="font-display text-base font-semibold">Add Opt-In Donor</h3>
              <button onClick={() => setShowDonorModal(false)} className="text-[#475569]">
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleAddDonor} className="space-y-3">
              <input
                type="text"
                required
                placeholder="Full Name"
                value={newDonor.name}
                onChange={(e) => setNewDonor({ ...newDonor, name: e.target.value })}
                className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm"
              />
              <input
                type="text"
                required
                placeholder="+923001234567"
                value={newDonor.phone}
                onChange={(e) => setNewDonor({ ...newDonor, phone: e.target.value })}
                className="w-full rounded-md border border-[#CBD5E1] px-3 py-2 text-sm"
              />
              <div className="grid grid-cols-2 gap-3">
                <select
                  value={newDonor.blood_group}
                  onChange={(e) => setNewDonor({ ...newDonor, blood_group: e.target.value })}
                  className="rounded-md border border-[#CBD5E1] px-3 py-2 text-sm"
                >
                  {BLOOD_GROUPS.map((bg) => (
                    <option key={bg} value={bg}>
                      {bg}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  required
                  placeholder="City"
                  value={newDonor.city}
                  onChange={(e) => setNewDonor({ ...newDonor, city: e.target.value })}
                  className="rounded-md border border-[#CBD5E1] px-3 py-2 text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowDonorModal(false)}
                  className="rounded-md border border-[#E2E8F0] px-3 py-2 text-sm font-medium text-[#475569]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-md bg-[#BE123C] px-4 py-2 text-sm font-semibold text-white"
                >
                  Save Donor
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

import React, { useCallback, useEffect, useMemo, useState } from 'react'
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Droplet,
  Mic,
  PhoneCall,
  PhoneOff,
  PhoneOutgoing,
  Play,
  Plus,
  RefreshCw,
  Search,
  Users,
  Volume2,
  X,
} from 'lucide-react'

const BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'O+', 'O-', 'AB+', 'AB-']

const OUTCOME_CHIP = {
  booked: { label: 'Booked', cls: 'bg-emerald-50 text-emerald-700 border-emerald-200' },
  declined: { label: 'Declined', cls: 'bg-gray-100 text-gray-700 border-gray-200' },
  no_answer: { label: 'No answer', cls: 'bg-amber-50 text-amber-700 border-amber-200' },
  ineligible: { label: 'Ineligible', cls: 'bg-slate-100 text-slate-700 border-slate-200' },
  reschedule: { label: 'Reschedule', cls: 'bg-sky-50 text-sky-700 border-sky-200' },
  failed: { label: 'Failed', cls: 'bg-red-50 text-[#B91C1C] border-red-200' },
  in_progress: { label: 'In progress', cls: 'bg-red-50 text-[#B91C1C] border-red-200 animate-pulse' },
}

function formatColHeader(isoDate, idx) {
  if (idx === 0) return 'Today'
  const d = new Date(`${isoDate}T00:00:00`)
  return d.toLocaleDateString('en-US', { weekday: 'short', day: 'numeric' })
}

function timeAgo(isoStr) {
  if (!isoStr) return ''
  const diffS = Math.max(0, Math.floor((Date.now() - new Date(isoStr).getTime()) / 1000))
  if (diffS < 60) return 'just now'
  if (diffS < 3600) return `${Math.floor(diffS / 60)}m ago`
  if (diffS < 86400) return `${Math.floor(diffS / 3600)}h ago`
  return `${Math.floor(diffS / 86400)}d ago`
}

function daysSince(isoDate) {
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
  const [activeTab, setActiveTab] = useState('children')
  const [search, setSearch] = useState('')
  const [selectedCell, setSelectedCell] = useState(null)
  const [expandedCallId, setExpandedCallId] = useState(null)
  const [startingPlan, setStartingPlan] = useState(false)
  const [browserMode, setBrowserMode] = useState(false)
  const [toast, setToast] = useState('')

  // Browser Web-Call state
  const [connectedCall, setConnectedCall] = useState(null)
  const [recording, setRecording] = useState(false)
  const [processingTurn, setProcessingTurn] = useState(false)
  const mediaRecorderRef = React.useRef(null)
  const audioChunksRef = React.useRef([])
  const audioPlayerRef = React.useRef(null)

  // Modals
  const [showTestModal, setShowTestModal] = useState(false)
  const [testPhone, setTestPhone] = useState('+92')
  const [testGroup, setTestGroup] = useState('O-')
  const [testSubmitting, setTestSubmitting] = useState(false)

  const [showDonorModal, setShowDonorModal] = useState(false)
  const [newDonor, setNewDonor] = useState({ name: '', phone: '+92', blood_group: 'O-', city: 'Gulshan, Karachi' })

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
      setError(err.message || 'Unable to reach BloodBank AI API')
    } finally {
      setLoading(false)
    }
  }, [])

  const isAgentRunning = Boolean(data?.agent?.is_running)

  useEffect(() => {
    fetchDashboard()
    const intervalMs = isAgentRunning ? 1000 : 3000
    const timer = setInterval(fetchDashboard, intervalMs)
    return () => clearInterval(timer)
  }, [fetchDashboard, isAgentRunning])

  const handleRunPlan = async (earliestOnly = true) => {
    setStartingPlan(true)
    try {
      const params = new URLSearchParams()
      if (earliestOnly) params.set('earliest_only', 'true')
      if (browserMode) params.set('browser_mode', 'true')
      const qs = params.toString()
      const url = qs ? `/api/dashboard/run-plan?${qs}` : '/api/dashboard/run-plan'
      const res = await fetch(url, { method: 'POST' })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const json = await res.json()
      if (json.status === 'already running') {
        showNotice('Agent is already running a plan.')
      } else if (browserMode) {
        showNotice('Browser call mode started — answer the incoming call card below.')
      } else {
        showNotice(
          earliestOnly
            ? 'Running earliest gap — watch Live agent activity.'
            : 'Running all gaps — watch Live agent activity.'
        )
      }
      setTimeout(fetchDashboard, 400)
    } catch (err) {
      showNotice(`Failed to start plan: ${err.message}`)
    } finally {
      setStartingPlan(false)
    }
  }

  const playAudioUrl = (url) => {
    if (!url) return
    try {
      if (audioPlayerRef.current) {
        audioPlayerRef.current.pause()
      }
      const audio = new Audio(url)
      audioPlayerRef.current = audio
      audio.play().catch(() => {})
    } catch {
      // Ignore autoplay errors
    }
  }

  const handleAnswerBrowserCall = async (call) => {
    try {
      const res = await fetch(`/api/webcall/${call.call_id}/answer`, { method: 'POST' })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const json = await res.json()
      setConnectedCall({
        ...call,
        status: 'connected',
        transcript: json.transcript,
      })
      playAudioUrl(json.audio_url)
    } catch (err) {
      showNotice(`Could not answer call: ${err.message}`)
    }
  }

  const handleDeclineBrowserCall = async (callId) => {
    try {
      await fetch(`/api/webcall/${callId}/decline`, { method: 'POST' })
      setConnectedCall(null)
      fetchDashboard()
    } catch (err) {
      showNotice(`Decline failed: ${err.message}`)
    }
  }

  const startRecording = async () => {
    if (recording || processingTurn || !connectedCall) return
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : ''
      const mr = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream)
      audioChunksRef.current = []
      mr.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) audioChunksRef.current.push(e.data)
      }
      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop())
        const blob = new Blob(audioChunksRef.current, { type: mr.mimeType || 'audio/webm' })
        await sendVoiceTurn(blob)
      }
      mediaRecorderRef.current = mr
      mr.start()
      setRecording(true)
    } catch (err) {
      showNotice(`Microphone access needed: ${err.message}`)
    }
  }

  const stopRecording = () => {
    if (!recording || !mediaRecorderRef.current) return
    setRecording(false)
    if (mediaRecorderRef.current.state !== 'inactive') {
      mediaRecorderRef.current.stop()
    }
  }

  const sendVoiceTurn = async (blob) => {
    if (!connectedCall) return
    setProcessingTurn(true)
    try {
      const form = new FormData()
      form.append('audio', blob, 'reply.webm')
      const res = await fetch(`/api/webcall/${connectedCall.call_id}/turn`, {
        method: 'POST',
        body: form,
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const json = await res.json()
      setConnectedCall((prev) =>
        prev
          ? {
              ...prev,
              transcript: json.transcript,
              ended: json.ended,
              outcome: json.outcome,
            }
          : null
      )
      playAudioUrl(json.audio_url)
      if (json.ended) {
        showNotice(`Call finished: ${json.outcome}`)
        setTimeout(() => {
          setConnectedCall(null)
          fetchDashboard()
        }, 2500)
      }
    } catch (err) {
      showNotice(`Voice turn failed: ${err.message}`)
    } finally {
      setProcessingTurn(false)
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
      showNotice(`Urdu test call placed to ${testPhone}.`)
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
      setNewDonor({ name: '', phone: '+92', blood_group: 'O-', city: 'Gulshan, Karachi' })
      showNotice('Donor saved.')
      fetchDashboard()
    } catch (err) {
      showNotice(`Failed to save donor: ${err.message}`)
    }
  }

  const cellMap = useMemo(() => {
    const map = new Map()
    for (const c of data?.calendar?.cells || []) {
      map.set(`${c.date}__${c.blood_group}`, c)
    }
    return map
  }, [data])

  const kpis = data?.kpis || {
    units_needed: 0,
    units_confirmed: 0,
    shortage_units: 0,
    calls_today: 0,
    booked_today_pct: 0,
  }
  const dates = data?.calendar?.dates || []
  const calls = data?.calls || []
  const children = data?.children || []
  const donors = data?.donors || []
  const slots = data?.slots || []
  const agentGaps = data?.agent?.gaps || []
  const [expandedGapIdx, setExpandedGapIdx] = useState(0)

  const q = search.trim().toLowerCase()
  const filteredChildren = children.filter(
    (c) => !q || c.name?.toLowerCase().includes(q) || c.blood_group?.toLowerCase().includes(q)
  )
  const filteredDonors = donors.filter(
    (d) =>
      !q ||
      d.name?.toLowerCase().includes(q) ||
      d.blood_group?.toLowerCase().includes(q) ||
      d.city?.toLowerCase().includes(q)
  )
  const filteredSlots = slots.filter(
    (s) =>
      !q ||
      s.blood_group?.toLowerCase().includes(q) ||
      s.date?.includes(q) ||
      s.donor_id?.toLowerCase().includes(q)
  )

  return (
    <div className="min-h-screen bg-gray-50 font-sans text-gray-900">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-gray-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#B91C1C] text-white shadow-sm">
              <Droplet className="h-5 w-5 fill-current" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-lg font-bold tracking-tight text-gray-900">BloodBank AI</span>
                <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-700">
                  {data?.centre_name || 'Fatimid Thalassemia Centre, Karachi'}
                </span>
                <span className="rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
                  Demo data
                </span>
              </div>
              <div className="mt-0.5 flex items-center gap-2 text-xs text-gray-500">
                <span
                  className={`inline-flex items-center gap-1.5 font-medium ${
                    isAgentRunning ? 'text-[#B91C1C]' : 'text-emerald-700'
                  }`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      isAgentRunning ? 'bg-[#B91C1C] animate-ping' : 'bg-emerald-500'
                    }`}
                  />
                  {isAgentRunning ? 'Agent calling…' : 'Agent idle'}
                </span>
                <span>·</span>
                <span>14-day forecast &amp; Urdu voice outreach</span>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-gray-200 bg-gray-50 px-3 py-2 text-xs font-medium text-gray-700 select-none">
              <input
                type="checkbox"
                checked={browserMode}
                onChange={(e) => setBrowserMode(e.target.checked)}
                className="h-3.5 w-3.5 accent-[#B91C1C]"
              />
              <span>Call in browser</span>
            </label>
            <button
              onClick={() => setShowTestModal(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-gray-200 bg-white px-3.5 py-2 text-sm font-medium text-gray-700 shadow-sm transition hover:bg-gray-50"
            >
              <PhoneOutgoing className="h-4 w-4 text-gray-500" />
              <span className="hidden sm:inline">Test Urdu call</span>
              <span className="sm:hidden">Test call</span>
            </button>
            <button
              onClick={() => handleRunPlan(false)}
              disabled={startingPlan || isAgentRunning}
              className="hidden items-center gap-1.5 rounded-xl border border-gray-200 bg-white px-3 py-2 text-xs font-medium text-gray-600 shadow-sm transition hover:bg-gray-50 disabled:opacity-60 sm:inline-flex"
            >
              Run all gaps
            </button>
            <button
              onClick={() => handleRunPlan(true)}
              disabled={startingPlan || isAgentRunning}
              className="inline-flex items-center gap-2 rounded-xl bg-[#B91C1C] px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-red-800 disabled:opacity-60"
            >
              {startingPlan || isAgentRunning ? (
                <RefreshCw className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4 fill-current" />
              )}
              <span>{isAgentRunning ? 'Agent running…' : "Run today's plan"}</span>
            </button>
          </div>
        </div>
      </header>

      {/* Toast */}
      {toast && (
        <div className="mx-auto mt-3 max-w-7xl px-4 sm:px-6">
          <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm font-medium text-emerald-800 shadow-sm">
            <span>{toast}</span>
            <button onClick={() => setToast('')} className="ml-4 text-emerald-700 hover:text-emerald-900">
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      <main className="mx-auto max-w-7xl space-y-6 px-4 py-6 sm:px-6">
        {/* Browser Web-Call Card (Ringing or Connected) */}
        {(data?.browser_call?.status === 'ringing' || connectedCall) && (
          <section className="rounded-xl border-2 border-[#B91C1C] bg-white p-5 shadow-md">
            {connectedCall ? (
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-full bg-emerald-100 text-emerald-700">
                      <Volume2 className="h-5 w-5" />
                    </span>
                    <div>
                      <p className="text-sm font-bold text-gray-900">
                        Connected: {connectedCall.donor_name} ({connectedCall.blood_group})
                      </p>
                      <p className="text-xs text-gray-500">
                        {connectedCall.ended
                          ? `Outcome: ${connectedCall.outcome}`
                          : 'Hold the button below to reply in Urdu'}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleDeclineBrowserCall(connectedCall.call_id)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-gray-200 px-3 py-1.5 text-xs font-semibold text-gray-700 hover:bg-gray-50"
                  >
                    <PhoneOff className="h-3.5 w-3.5 text-[#B91C1C]" /> End
                  </button>
                </div>

                <pre className="max-h-44 overflow-y-auto whitespace-pre-wrap rounded-xl border border-gray-200 bg-gray-50 p-3 font-sans text-xs leading-relaxed text-gray-800">
                  {connectedCall.transcript}
                </pre>

                {!connectedCall.ended && (
                  <div className="flex flex-col items-center gap-2">
                    <button
                      type="button"
                      onPointerDown={startRecording}
                      onPointerUp={stopRecording}
                      onPointerCancel={stopRecording}
                      disabled={processingTurn}
                      className={`touch-none select-none inline-flex w-full max-w-xs items-center justify-center gap-2 rounded-xl px-6 py-4 text-sm font-bold text-white shadow-sm transition ${
                        recording
                          ? 'bg-red-700 ring-4 ring-red-200 scale-[0.99]'
                          : processingTurn
                          ? 'bg-gray-400'
                          : 'bg-[#B91C1C] hover:bg-red-800'
                      }`}
                    >
                      <Mic className="h-5 w-5" />
                      <span>
                        {recording
                          ? 'Listening… release to send'
                          : processingTurn
                          ? 'Thinking & speaking…'
                          : 'Hold to speak (Urdu)'}
                      </span>
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <span className="flex h-11 w-11 items-center justify-center rounded-full bg-red-100 text-[#B91C1C] animate-bounce">
                    <PhoneCall className="h-5 w-5" />
                  </span>
                  <div>
                    <p className="text-base font-bold text-gray-900">
                      📞 Incoming call for {data.browser_call.donor_name} ({data.browser_call.blood_group})
                    </p>
                    <p className="text-xs text-gray-500">
                      For {data.browser_call.needed_date} · Auto-skips in{' '}
                      {Math.max(0, 20 - (data.browser_call.ring_elapsed_s || 0))}s
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    onClick={() => handleDeclineBrowserCall(data.browser_call.call_id)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-gray-200 bg-white px-4 py-2.5 text-sm font-semibold text-gray-700 hover:bg-gray-50"
                  >
                    <PhoneOff className="h-4 w-4 text-[#B91C1C]" /> Decline
                  </button>
                  <button
                    type="button"
                    onClick={() => handleAnswerBrowserCall(data.browser_call)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-emerald-700"
                  >
                    <PhoneCall className="h-4 w-4" /> Answer
                  </button>
                </div>
              </div>
            )}
          </section>
        )}

        {/* Error state */}
        {error && (
          <div className="flex items-center gap-2.5 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-[#B91C1C]">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>Could not sync with server: {error}</span>
          </div>
        )}

        {/* KPI Row (4 cards) */}
        <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {loading ? (
            [0, 1, 2, 3].map((i) => (
              <div key={i} className="h-28 animate-pulse rounded-xl border border-gray-200 bg-white p-5 shadow-sm" />
            ))
          ) : (
            <>
              <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-gray-500">Units needed next 14 days</p>
                <p className="mt-2 text-3xl font-bold tabular-nums text-gray-900">{kpis.units_needed}</p>
                <p className="mt-1 text-xs text-gray-500">{children.length} registered children</p>
              </div>

              <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-gray-500">Units confirmed</p>
                <p className="mt-2 text-3xl font-bold tabular-nums text-emerald-700">{kpis.units_confirmed}</p>
                <p className="mt-1 text-xs text-gray-500">Booked donor appointments</p>
              </div>

              <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-gray-500">Shortage units</p>
                <p
                  className={`mt-2 text-3xl font-bold tabular-nums ${
                    kpis.shortage_units > 0 ? 'text-[#B91C1C]' : 'text-emerald-700'
                  }`}
                >
                  {kpis.shortage_units}
                </p>
                <p className="mt-1 text-xs text-gray-500">
                  {kpis.shortage_units > 0 ? 'Requires donor outreach' : 'All 14 days covered'}
                </p>
              </div>

              <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-medium text-gray-500">Calls today</p>
                <div className="mt-2 flex items-baseline gap-2">
                  <p className="text-3xl font-bold tabular-nums text-gray-900">{kpis.calls_today}</p>
                  <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">
                    {kpis.booked_today_pct}% booked
                  </span>
                </div>
                <p className="mt-1 text-xs text-gray-500">{calls.length} total calls in log</p>
              </div>
            </>
          )}
        </section>

        {/* Main Two-Column Area */}
        <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          {/* Left (wide): 14-day Blood Supply Heatmap */}
          <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm lg:col-span-7 xl:col-span-8">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-gray-900">Blood supply — next 14 days</h2>
                <p className="text-xs text-gray-500">
                  Confirmed / needed units. Hover or tap any cell to see which children need it.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3 text-xs font-medium text-gray-600">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm bg-emerald-500" /> Covered
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm bg-amber-400" /> Partly
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm bg-red-500" /> Gap
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-sm bg-gray-200" /> No need
                </span>
              </div>
            </div>

            {loading ? (
              <div className="h-64 animate-pulse rounded-lg bg-gray-100" />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-center text-xs tabular-nums">
                  <thead>
                    <tr className="border-b border-gray-200 text-gray-500">
                      <th className="sticky left-0 z-10 bg-white px-2.5 py-2.5 text-left font-semibold">
                        Group
                      </th>
                      {dates.map((d, idx) => (
                        <th
                          key={d}
                          className={`min-w-[54px] px-1 py-2.5 font-medium ${
                            idx === 0 ? 'rounded-t-lg bg-red-50/70 font-semibold text-[#B91C1C]' : ''
                          }`}
                        >
                          {formatColHeader(d, idx)}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {BLOOD_GROUPS.map((bg) => (
                      <tr key={bg}>
                        <td className="sticky left-0 z-10 bg-white px-2.5 py-2 text-left font-bold text-gray-900">
                          {bg}
                        </td>
                        {dates.map((d, idx) => {
                          const cell = cellMap.get(`${d}__${bg}`)
                          const isToday = idx === 0
                          if (!cell || cell.needed === 0) {
                            return (
                              <td key={d} className={`p-1 ${isToday ? 'bg-red-50/30' : ''}`}>
                                <div className="rounded-md bg-gray-50 py-1.5 text-gray-300">—</div>
                              </td>
                            )
                          }
                          const cellCls =
                            cell.status === 'green'
                              ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                              : cell.status === 'amber'
                              ? 'bg-amber-50 text-amber-800 border-amber-200'
                              : 'bg-red-50 text-[#B91C1C] border-red-200 font-semibold'
                          const childNames = (cell.children || [])
                            .map((ch) => `${ch.name} (${ch.units_needed}u)`)
                            .join(', ')
                          return (
                            <td key={d} className={`p-1 ${isToday ? 'bg-red-50/30' : ''}`}>
                              <button
                                type="button"
                                onClick={() => setSelectedCell(cell)}
                                title={childNames ? `${bg} on ${d}: ${childNames}` : `${bg} on ${d}`}
                                className={`w-full rounded-md border py-1.5 transition hover:ring-2 hover:ring-gray-300 ${cellCls}`}
                              >
                                {cell.booked}/{cell.needed}
                              </button>
                            </td>
                          )
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* Tap/click detail bar for mobile & desktop */}
            {selectedCell && (
              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-gray-200 bg-gray-50 px-3.5 py-2.5 text-xs">
                <div>
                  <span className="font-semibold text-gray-900">
                    {selectedCell.blood_group} on {selectedCell.date}:
                  </span>{' '}
                  <span className="text-gray-600">
                    {selectedCell.booked} confirmed / {selectedCell.needed} needed —{' '}
                    {(selectedCell.children || []).map((c) => `${c.name} (${c.units_needed}u)`).join(', ')}
                  </span>
                </div>
                <button onClick={() => setSelectedCell(null)} className="text-gray-400 hover:text-gray-700">
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}
          </div>

          {/* Right: Live Agent Activity Feed */}
          <div className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm lg:col-span-5 xl:col-span-4">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-semibold text-gray-900">Live agent activity</h2>
              <span className="text-xs text-gray-400">Newest first</span>
            </div>

            {/* Current Run Stepper (collapsed per gap, newest first) */}
            {(isAgentRunning || agentGaps.length > 0) && (
              <div className="mb-4 space-y-2 rounded-xl border border-gray-200 bg-gray-50/80 p-3">
                <div className="flex items-center justify-between text-xs font-semibold text-gray-700">
                  <span className="inline-flex items-center gap-1.5">
                    <PhoneCall className={`h-3.5 w-3.5 ${isAgentRunning ? 'text-[#B91C1C]' : 'text-gray-500'}`} />
                    {isAgentRunning ? 'Current run in progress…' : 'Current run summary'}
                  </span>
                  <span className="text-[11px] font-normal text-gray-500">{agentGaps.length} gap(s)</span>
                </div>
                {agentGaps.map((g, idx) => {
                  const isExpanded = expandedGapIdx === idx || g.status === 'running'
                  const badgeCls =
                    g.status === 'covered'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : g.status === 'follow_up'
                      ? 'bg-amber-50 text-amber-800 border-amber-200'
                      : 'bg-red-50 text-[#B91C1C] border-red-200 animate-pulse'
                  const badgeText =
                    g.status === 'running'
                      ? 'Calling…'
                      : g.message || (g.status === 'covered' ? 'Covered' : 'Needs staff follow-up')
                  return (
                    <div key={`${g.date}-${g.blood_group}-${idx}`} className="rounded-lg border border-gray-200 bg-white">
                      <button
                        type="button"
                        onClick={() => setExpandedGapIdx(isExpanded ? -1 : idx)}
                        className="flex w-full items-center justify-between gap-2 px-3 py-2 text-left text-xs"
                      >
                        <div className="flex items-center gap-2 font-medium text-gray-900">
                          <span className="rounded bg-red-50 px-1.5 py-0.5 font-bold text-[#B91C1C]">
                            {g.blood_group}
                          </span>
                          <span>
                            {g.units_short}u · {g.date}
                          </span>
                        </div>
                        <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${badgeCls}`}>
                          {badgeText}
                        </span>
                      </button>
                      {isExpanded && g.attempts && g.attempts.length > 0 && (
                        <div className="border-t border-gray-100 px-3 py-2 space-y-1">
                          {g.attempts.map((a, aIdx) => (
                            <div key={aIdx} className="flex items-center justify-between text-[11px] text-gray-600">
                              <span>{a.donor_name}</span>
                              <span className="font-medium capitalize">
                                {a.outcome === 'booked' ? 'Booked ✓' : a.outcome.replace('_', ' ')}
                              </span>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}

            {loading ? (
              <div className="space-y-3">
                {[0, 1, 2, 3].map((i) => (
                  <div key={i} className="h-20 animate-pulse rounded-xl bg-gray-100" />
                ))}
              </div>
            ) : calls.length === 0 ? (
              <div className="rounded-xl border border-dashed border-gray-200 p-8 text-center text-xs text-gray-500">
                No agent calls yet. Click <strong>Run today&apos;s plan</strong> to start calling donors.
              </div>
            ) : (
              <div className="max-h-[420px] space-y-2.5 overflow-y-auto pr-1">
                {calls.map((call) => {
                  const chip = OUTCOME_CHIP[call.outcome] || OUTCOME_CHIP.declined
                  const isOpen = expandedCallId === call.id
                  return (
                    <div
                      key={call.id}
                      className="rounded-xl border border-gray-200 bg-gray-50/70 p-3 transition hover:bg-gray-50"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-semibold text-gray-900">
                              {call.donor_name || call.donor_id}
                            </span>
                            {call.blood_group && (
                              <span className="rounded-md border border-gray-200 bg-white px-1.5 py-0.5 text-[11px] font-bold text-[#B91C1C]">
                                {call.blood_group}
                              </span>
                            )}
                          </div>
                          <p className="mt-0.5 text-[11px] text-gray-500 tabular-nums">
                            {timeAgo(call.started_at)} · {call.duration_s || 0}s
                          </p>
                        </div>
                        <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${chip.cls}`}>
                          {chip.label}
                        </span>
                      </div>

                      {call.transcript && (
                        <div className="mt-2">
                          <button
                            type="button"
                            onClick={() => setExpandedCallId(isOpen ? null : call.id)}
                            className="inline-flex items-center gap-1 text-xs font-medium text-[#B91C1C] hover:underline"
                          >
                            {isOpen ? (
                              <>
                                Hide transcript <ChevronUp className="h-3.5 w-3.5" />
                              </>
                            ) : (
                              <>
                                Read Roman Urdu transcript <ChevronDown className="h-3.5 w-3.5" />
                              </>
                            )}
                          </button>
                          {isOpen && (
                            <pre className="mt-2 whitespace-pre-wrap rounded-lg border border-gray-200 bg-white p-2.5 font-sans text-xs leading-relaxed text-gray-700">
                              {call.transcript}
                            </pre>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </section>

        {/* Bottom Section: Children | Donors | Bookings */}
        <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-gray-200 pb-3">
            <div className="flex items-center gap-2">
              {[
                { id: 'children', label: `Children (${children.length})`, icon: Users },
                { id: 'donors', label: `Donors (${donors.length})`, icon: Droplet },
                { id: 'bookings', label: `Bookings (${slots.length})`, icon: Calendar },
              ].map((t) => {
                const Icon = t.icon
                const active = activeTab === t.id
                return (
                  <button
                    key={t.id}
                    onClick={() => setActiveTab(t.id)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                      active ? 'bg-[#B91C1C] text-white' : 'text-gray-600 hover:bg-gray-100'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {t.label}
                  </button>
                )
              })}
            </div>

            <div className="flex items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-gray-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search name, group, area…"
                  className="w-52 rounded-lg border border-gray-200 bg-gray-50 py-1.5 pl-9 pr-3 text-sm focus:border-[#B91C1C] focus:bg-white focus:outline-none sm:w-64"
                />
              </div>
              {activeTab === 'donors' && (
                <button
                  onClick={() => setShowDonorModal(true)}
                  className="inline-flex items-center gap-1 rounded-lg border border-gray-200 bg-white px-3 py-1.5 text-sm font-medium text-gray-700 hover:bg-gray-50"
                >
                  <Plus className="h-4 w-4" /> Add donor
                </button>
              )}
            </div>
          </div>

          {activeTab === 'children' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs tabular-nums sm:text-sm">
                <thead className="border-b border-gray-200 bg-gray-50 text-xs uppercase text-gray-500">
                  <tr>
                    <th className="px-3 py-2.5">Child Name</th>
                    <th className="px-3 py-2.5">Age</th>
                    <th className="px-3 py-2.5">Blood Group</th>
                    <th className="px-3 py-2.5">Interval</th>
                    <th className="px-3 py-2.5">Next Transfusion</th>
                    <th className="px-3 py-2.5">Units</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {filteredChildren.map((c) => (
                    <tr key={c.id} className="hover:bg-gray-50">
                      <td className="px-3 py-2.5 font-medium text-gray-900">{c.name}</td>
                      <td className="px-3 py-2.5 text-gray-500">{c.age ? `${c.age} yrs` : '—'}</td>
                      <td className="px-3 py-2.5 font-bold text-[#B91C1C]">{c.blood_group}</td>
                      <td className="px-3 py-2.5 text-gray-500">Every {c.interval_days}d</td>
                      <td className="px-3 py-2.5 text-gray-700">{c.next_transfusion}</td>
                      <td className="px-3 py-2.5 font-semibold">{c.units_needed}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === 'donors' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs tabular-nums sm:text-sm">
                <thead className="border-b border-gray-200 bg-gray-50 text-xs uppercase text-gray-500">
                  <tr>
                    <th className="px-3 py-2.5">Donor</th>
                    <th className="px-3 py-2.5">Group</th>
                    <th className="px-3 py-2.5">Area</th>
                    <th className="px-3 py-2.5">Eligibility</th>
                    <th className="px-3 py-2.5">Response Rate</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {filteredDonors.map((d) => {
                    const daysDon = daysSince(d.last_donation)
                    const daysCall = daysSince(d.last_called)
                    const in90 = daysDon !== null && daysDon < 90
                    const in7 = daysCall !== null && daysCall < 7
                    const eligible = d.consent && !in90 && !in7
                    const rate = d.times_called > 0 ? Math.round((d.times_said_yes / d.times_called) * 100) : 50
                    return (
                      <tr key={d.id} className="hover:bg-gray-50">
                        <td className="px-3 py-2.5">
                          <div className="font-medium text-gray-900">{d.name}</div>
                          <div className="text-xs text-gray-500">{d.phone}</div>
                        </td>
                        <td className="px-3 py-2.5 font-bold text-[#B91C1C]">{d.blood_group}</td>
                        <td className="px-3 py-2.5 text-gray-600">{d.city}</td>
                        <td className="px-3 py-2.5">
                          {eligible ? (
                            <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                              Eligible
                            </span>
                          ) : in90 ? (
                            <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                              Donated {daysDon} days ago
                            </span>
                          ) : (
                            <span className="rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-semibold text-gray-600">
                              Cooldown
                            </span>
                          )}
                        </td>
                        <td className="px-3 py-2.5">
                          <div className="flex items-center gap-2">
                            <div className="h-2 w-20 overflow-hidden rounded-full bg-gray-200">
                              <div className="h-full rounded-full bg-emerald-500" style={{ width: `${rate}%` }} />
                            </div>
                            <span className="text-xs text-gray-600">
                              {d.times_said_yes || 0}/{d.times_called || 0}
                            </span>
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}

          {activeTab === 'bookings' && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs tabular-nums sm:text-sm">
                <thead className="border-b border-gray-200 bg-gray-50 text-xs uppercase text-gray-500">
                  <tr>
                    <th className="px-3 py-2.5">Date</th>
                    <th className="px-3 py-2.5">Time</th>
                    <th className="px-3 py-2.5">Blood Group</th>
                    <th className="px-3 py-2.5">Donor ID</th>
                    <th className="px-3 py-2.5">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {filteredSlots.map((s) => (
                    <tr key={s.id} className="hover:bg-gray-50">
                      <td className="px-3 py-2.5 font-medium text-gray-900">{s.date}</td>
                      <td className="px-3 py-2.5 text-gray-600">{s.time}</td>
                      <td className="px-3 py-2.5 font-bold text-[#B91C1C]">{s.blood_group}</td>
                      <td className="px-3 py-2.5 text-gray-600">{s.donor_id || '—'}</td>
                      <td className="px-3 py-2.5">
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                          <CheckCircle2 className="h-3.5 w-3.5" /> {s.status}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </main>

      {/* Test Urdu Call Modal */}
      {showTestModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-xl border border-gray-200 bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-semibold text-gray-900">Place Test Urdu Call</h3>
              <button onClick={() => setShowTestModal(false)} className="text-gray-400 hover:text-gray-700">
                <X className="h-4 w-4" />
              </button>
            </div>
            <form onSubmit={handleTestCall} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-gray-600">Verified Phone Number (E.164)</label>
                <input
                  type="text"
                  required
                  value={testPhone}
                  onChange={(e) => setTestPhone(e.target.value)}
                  placeholder="+923001234567"
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-[#B91C1C] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-600">Blood Group</label>
                <select
                  value={testGroup}
                  onChange={(e) => setTestGroup(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-[#B91C1C] focus:outline-none"
                >
                  {BLOOD_GROUPS.map((bg) => (
                    <option key={bg} value={bg}>
                      {bg}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowTestModal(false)}
                  className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={testSubmitting}
                  className="rounded-lg bg-[#B91C1C] px-4 py-2 text-sm font-semibold text-white hover:bg-red-800 disabled:opacity-60"
                >
                  {testSubmitting ? 'Calling…' : 'Call now'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Add Donor Modal */}
      {showDonorModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-gray-900/40 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-xl border border-gray-200 bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-base font-semibold text-gray-900">Add Opt-In Donor</h3>
              <button onClick={() => setShowDonorModal(false)} className="text-gray-400 hover:text-gray-700">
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
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-[#B91C1C] focus:outline-none"
              />
              <input
                type="text"
                required
                placeholder="+923001234567"
                value={newDonor.phone}
                onChange={(e) => setNewDonor({ ...newDonor, phone: e.target.value })}
                className="w-full rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-[#B91C1C] focus:outline-none"
              />
              <div className="grid grid-cols-2 gap-3">
                <select
                  value={newDonor.blood_group}
                  onChange={(e) => setNewDonor({ ...newDonor, blood_group: e.target.value })}
                  className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-[#B91C1C] focus:outline-none"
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
                  placeholder="Area, Karachi"
                  value={newDonor.city}
                  onChange={(e) => setNewDonor({ ...newDonor, city: e.target.value })}
                  className="rounded-lg border border-gray-300 px-3 py-2 text-sm focus:border-[#B91C1C] focus:outline-none"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowDonorModal(false)}
                  className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-lg bg-[#B91C1C] px-4 py-2 text-sm font-semibold text-white hover:bg-red-800"
                >
                  Save donor
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

import { useEffect, useMemo, useState } from 'react'
import ReactFlow, { Background, Controls, Edge, Node } from 'reactflow'
import 'reactflow/dist/style.css'
import { LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer } from 'recharts'

type Ev = {
  seq: number
  ts: number
  kind: string
  node_id: string | null
  payload: any
}

type NodeState = 'pending' | 'running' | 'passed' | 'failed' | 'aborted'

const STATE_COLORS: Record<NodeState, string> = {
  pending: '#334155',
  running: '#f59e0b',
  passed: '#10b981',
  failed: '#ef4444',
  aborted: '#6b7280',
}

export default function App() {
  const [events, setEvents] = useState<Ev[]>([])
  const [cursor, setCursor] = useState<number>(-1)
  const [selected, setSelected] = useState<string | null>(null)
  const [isMock, setIsMock] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let es: EventSource | null = null;
    let timeout: ReturnType<typeof setTimeout>;

    const fallbackToMock = async () => {
      setIsMock(true);
      try {
        const res = await fetch('/mock_trace.json');
        if (!res.ok) {
          setError(`HTTP ${res.status}: Failed to load mock_trace.json`);
          return;
        }
        const text = await res.text();
        const lines = text.split('\n').filter(l => l.trim() !== '');
        if (lines.length === 0) {
          setError("mock_trace.json is empty.");
          return;
        }
        const evs = lines.map(l => JSON.parse(l));
        setEvents(evs);
        setCursor(evs.length > 0 ? evs[evs.length - 1].seq : -1);
      } catch (e: any) {
        setError(`Crash: ${e.message}`);
      }
    };

    try {
      es = new EventSource('/api/stream');
      
      timeout = setTimeout(() => {
        if (events.length === 0) {
          es?.close();
          fallbackToMock();
        }
      }, 2000);

      es.onmessage = (m) => {
        clearTimeout(timeout);
        try {
          const ev = JSON.parse(m.data);
          setEvents((prev) => [...prev, ev]);
        } catch {}
      };
      
      es.onerror = () => {
        clearTimeout(timeout);
        es?.close();
        fallbackToMock();
      };
    } catch (e: any) {
      fallbackToMock();
    }

    return () => {
      clearTimeout(timeout);
      es?.close();
    };
  }, [])

  const visible = useMemo(() => {
    if (cursor < 0) return events
    return events.filter((e) => e.seq <= cursor)
  }, [events, cursor])

  const { nodes, edges } = useMemo(() => {
    try {
      const planEv = visible.find((e) => e.kind === 'plan_start')
      if (!planEv || !planEv.payload || !planEv.payload.nodes) return { nodes: [], edges: [] }

      const specs: { id: string; tool: string; deps: string[] }[] = planEv.payload.nodes || []
      const stateById: Record<string, NodeState> = {}
      for (const s of specs) stateById[s.id] = 'pending'
      for (const e of visible) {
        if (e.kind === 'node_start' && e.node_id) stateById[e.node_id] = 'running'
        if (e.kind === 'node_end' && e.node_id) {
          stateById[e.node_id] = (e.payload.state || 'pending') as NodeState
        }
      }

      const layer: Record<string, number> = {}
      const visit = (id: string): number => {
        if (id in layer) return layer[id]
        const spec = specs.find((s) => s.id === id)
        if (!spec) return 0
        const l = spec.deps.length === 0 ? 0 : 1 + Math.max(...spec.deps.map(visit))
        layer[id] = l
        return l
      }
      specs.forEach((s) => visit(s.id))
      const perLayer: Record<number, number> = {}

      const rfNodes: Node[] = specs.map((s) => {
        const l = layer[s.id] || 0
        const idx = perLayer[l] = (perLayer[l] || 0) + 1
        return {
          id: s.id,
          position: { x: l * 240, y: idx * 100 },
          data: {
            label: (
              <div style={{ textAlign: 'center' }}>
                <div style={{ fontSize: 11, opacity: 0.6 }}>{s.tool}</div>
                <div style={{ fontWeight: 600 }}>{s.id}</div>
                <div style={{ fontSize: 10, opacity: 0.7 }}>{stateById[s.id]}</div>
              </div>
            ),
          },
          style: {
            background: STATE_COLORS[stateById[s.id] || 'pending'],
            color: 'white',
            border: selected === s.id ? '2px solid #fff' : '1px solid #1e293b',
            borderRadius: 8,
            padding: 4,
            width: 160,
          },
        }
      })

      const rfEdges: Edge[] = []
      for (const s of specs) {
        for (const d of s.deps) {
          rfEdges.push({
            id: `${d}->${s.id}`, source: d, target: s.id,
            animated: stateById[s.id] === 'running',
            style: { stroke: '#475569' },
          })
        }
      }
      return { nodes: rfNodes, edges: rfEdges }
    } catch (err) {
      console.error("DAG parse error:", err);
      return { nodes: [], edges: [] };
    }
  }, [visible, selected])

  const selectedEv = useMemo(() => {
    if (!selected) return null
    return visible.find((e) => e.kind === 'node_end' && e.node_id === selected) || null
  }, [visible, selected])

  const { totalTokens, spark } = useMemo(() => {
    let t = 0
    const points: { i: number; tokens: number }[] = []
    let idx = 0
    for (const e of visible) {
      if (e.kind === 'llm_call') {
        t += (e.payload.prompt_tokens || 0) + (e.payload.completion_tokens || 0)
        points.push({ i: idx++, tokens: t })
      }
    }
    return { totalTokens: t, spark: points }
  }, [visible])

  const maxSeq = events.length ? events[events.length - 1].seq : 0

  return (
    <div style={{ display: 'grid', gridTemplateColumns: '1fr 360px', height: '100vh', background: '#0b1220' }}>
      <div style={{ display: 'flex', flexDirection: 'column', minHeight: 0 }}>
        <header style={{ padding: '10px 16px', borderBottom: '1px solid #1e293b', display: 'flex', justifyContent: 'space-between' }}>
          <div style={{ fontWeight: 700, letterSpacing: 2 }}>VERITY // CONSOLE</div>
          <div style={{ fontSize: 12, opacity: 0.7 }}>
            {events.length} events {cursor >= 0 ? `· scrub @ ${cursor}` : '· LIVE'} {isMock && '(Mock Mode)'}
          </div>
        </header>

        {error ? (
          <div style={{ padding: 20, color: '#ef4444' }}>
            <h2>Failed to load trace</h2>
            <p>{error}</p>
          </div>
        ) : (
          <div style={{ flex: 1, minHeight: 0 }}>
            <ReactFlow nodes={nodes} edges={edges} fitView onNodeClick={(_, n) => setSelected(n.id)}>
              <Background color="#1e293b" gap={20} />
              <Controls />
            </ReactFlow>
          </div>
        )}

        <footer style={{ padding: 10, borderTop: '1px solid #1e293b' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <button onClick={() => setCursor(-1)} style={btnStyle(cursor === -1)}>LIVE</button>
            <input type="range" min={0} max={maxSeq} value={cursor < 0 ? maxSeq : cursor} onChange={(e) => setCursor(Number(e.target.value))} style={{ flex: 1 }} />
          </div>
        </footer>
      </div>

      <aside style={{ borderLeft: '1px solid #1e293b', padding: 16, overflowY: 'auto' }}>
        <h3 style={{ margin: 0, marginBottom: 8, fontSize: 13, opacity: 0.7 }}>EVIDENCE</h3>
        {selectedEv ? (
          <div style={{ fontSize: 12, fontFamily: 'monospace', background: '#0f172a', padding: 10, borderRadius: 6 }}>
            <div><b>node:</b> {selectedEv.node_id}</div>
            <div><b>state:</b> <span style={{ color: STATE_COLORS[(selectedEv.payload.state || 'pending') as NodeState] }}>{selectedEv.payload.state}</span></div>
            <div><b>reason:</b> {selectedEv.payload.reason}</div>
            {selectedEv.payload.artifact && (
              <>
                <div style={{ marginTop: 8 }}><b>artifact:</b> {selectedEv.payload.artifact}</div>
                <div style={{ wordBreak: 'break-all' }}><b>sha256:</b> {selectedEv.payload.sha}</div>
              </>
            )}
          </div>
        ) : (
          <div style={{ fontSize: 12, opacity: 0.5 }}>click a node</div>
        )}

        <h3 style={{ marginTop: 24, marginBottom: 8, fontSize: 13, opacity: 0.7 }}>COST</h3>
        <div style={{ fontSize: 24, fontWeight: 700 }}>{totalTokens.toLocaleString()}</div>
        <div style={{ fontSize: 11, opacity: 0.6 }}>tokens</div>
        <div style={{ height: 80, marginTop: 8 }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={spark}>
              <XAxis dataKey="i" hide /><YAxis hide /><Tooltip />
              <Line type="monotone" dataKey="tokens" stroke="#10b981" dot={false} strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </aside>
    </div>
  )
}

const btnStyle = (active: boolean): React.CSSProperties => ({
  padding: '6px 14px', background: active ? '#10b981' : '#1e293b',
  color: 'white', border: 'none', borderRadius: 6, fontWeight: 600, cursor: 'pointer',
})
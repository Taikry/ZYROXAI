import React, { useEffect, useState } from 'react';
import { useLanguage } from '../hooks/useLanguage';
import {
  X,
  Play,
  CheckCircle2,
  AlertCircle,
  Terminal,
  Activity,
  Cpu,
  ChevronRight,
  Bot,
  ExternalLink,
  Sparkles,
} from 'lucide-react';

interface TerminalModalProps {
  isOpen: boolean;
  onClose: () => void;
}

interface LiveAgentSummary {
  id: string;
  name: string;
  bias: string;
  confidence?: number;
  status: string;
  latency_ms?: number;
}

interface LiveTerminalScanResult {
  symbol: string;
  verifiedPrice: number | null;
  spreadPoints: number | null;
  decision: string;
  setupStatus: string;
  confluenceScore: number;
  gatePassed: boolean;
  summary: string;
  entryPrice: number | null;
  stopLoss: number | null;
  takeProfit1: number | null;
  agents: LiveAgentSummary[];
  timestamp: string;
}

export const TerminalModal: React.FC<TerminalModalProps> = ({ isOpen, onClose }) => {
  const { isKhmer, t } = useLanguage();
  const [activeSymbol, setActiveSymbol] = useState<'XAUUSD' | 'BTCUSDT' | 'EURUSD'>('XAUUSD');
  const [isScanning, setIsScanning] = useState<boolean>(false);
  const [scanError, setScanError] = useState<string | null>(null);
  const [scanResult, setScanResult] = useState<LiveTerminalScanResult | null>(null);
  const [stageFlags, setStageFlags] = useState<{ feed: boolean; agents: boolean; gate: boolean }>({
    feed: false,
    agents: false,
    gate: false,
  });

  const handleStartScan = async (targetSymbol: 'XAUUSD' | 'BTCUSDT' | 'EURUSD' = activeSymbol) => {
    setIsScanning(true);
    setScanError(null);
    setStageFlags({ feed: true, agents: false, gate: false });

    try {
      if (targetSymbol === 'XAUUSD') {
        const res = await fetch('/api/v1/xauusd/signals/live-analysis?trade_style=INTRADAY');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();
        setStageFlags({ feed: true, agents: true, gate: true });

        const consensus = data.consensus || {};
        const levels = consensus.trade_levels || {};
        const rawAgents = Array.isArray(data.all_agents) ? data.all_agents : [];

        setScanResult({
          symbol: 'XAUUSD',
          verifiedPrice: typeof data.verified_price === 'number' ? data.verified_price : null,
          spreadPoints: typeof data.spread_points === 'number' ? data.spread_points : null,
          decision: String(consensus.decision || 'WAIT').toUpperCase(),
          setupStatus: consensus.gate_passed ? 'APPROVE' : 'WAIT',
          confluenceScore: Number(consensus.confluence_score || 0),
          gatePassed: Boolean(consensus.gate_passed),
          summary: String(consensus.summary || 'Multi-agent quorum evaluated.'),
          entryPrice: levels.entry_price != null ? Number(levels.entry_price) : null,
          stopLoss: levels.stop_loss != null ? Number(levels.stop_loss) : null,
          takeProfit1: levels.take_profit_1 != null ? Number(levels.take_profit_1) : null,
          agents: rawAgents.slice(0, 8).map((a: any) => ({
            id: String(a.id || ''),
            name: String(a.name || a.id || 'Agent'),
            bias: String(a.bias || 'NEUTRAL'),
            confidence: typeof a.confidence === 'number' ? a.confidence : undefined,
            status: String(a.status || 'SUCCESS'),
            latency_ms: typeof a.latency_ms === 'number' ? a.latency_ms : undefined,
          })),
          timestamp: String(data.timestamp || new Date().toISOString()),
        });
      } else {
        const category = targetSymbol === 'BTCUSDT' ? 'CRYPTO' : 'FOREX';
        const [setupRes, fleetRes] = await Promise.all([
          fetch(`/api/v1/best-setup?category=${category}&trade_style=INTRADAY`),
          fetch('/api/v1/agents/fleet'),
        ]);
        if (!setupRes.ok) throw new Error(`Setup HTTP ${setupRes.status}`);
        const setupData = await setupRes.json();
        const fleetData = fleetRes.ok ? await fleetRes.json() : {};
        setStageFlags({ feed: true, agents: true, gate: true });

        const allSetups = Array.isArray(setupData.all_setups) ? setupData.all_setups : [];
        const match =
          allSetups.find((s: any) => String(s.symbol || '').toUpperCase() === targetSymbol) ||
          setupData.best_setup ||
          {};
        const fleetAgents = Array.isArray(fleetData.institutional_agents)
          ? fleetData.institutional_agents
          : [];
        const statusUpper = String(match.setup_status || 'WAIT').toUpperCase();

        setScanResult({
          symbol: targetSymbol,
          verifiedPrice:
            typeof match.verified_price === 'number' && match.verified_price > 0
              ? match.verified_price
              : null,
          spreadPoints: null,
          decision: String(match.proposed_direction || match.market_bias || 'WAIT').toUpperCase(),
          setupStatus: statusUpper,
          confluenceScore: Number(match.ai_score || match.confidence_score || 0),
          gatePassed: statusUpper === 'APPROVE',
          summary: String(
            match.reason_summary ||
              match.error ||
              `Live ${targetSymbol} evaluation complete (${statusUpper}).`
          ),
          entryPrice: match.entry_price != null ? Number(match.entry_price) : null,
          stopLoss: match.stop_loss != null ? Number(match.stop_loss) : null,
          takeProfit1: match.take_profit_1 != null ? Number(match.take_profit_1) : null,
          agents: fleetAgents.map((a: any) => ({
            id: String(a.id || ''),
            name: String(isKhmer && a.name_kh ? a.name_kh : a.name || a.id || 'Agent'),
            bias: String(a.status || 'READY'),
            confidence: typeof a.weight === 'number' ? Math.round(a.weight * 100) : undefined,
            status: String(a.execution_state || a.status || 'READY'),
          })),
          timestamp: String(setupData.timestamp_utc || new Date().toISOString()),
        });
      }
    } catch (err: any) {
      setScanError(err?.message || 'Unable to connect to live consensus engine.');
      setStageFlags({ feed: false, agents: false, gate: false });
    } finally {
      setIsScanning(false);
    }
  };

  useEffect(() => {
    if (isOpen) {
      handleStartScan(activeSymbol);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const pipelineStages = [
    {
      num: 1,
      done: stageFlags.feed,
      labelEn: `Real-Time Feed Sync (${activeSymbol} Spot / MT5 / OANDA)`,
      labelKh: `ទាញទិន្នន័យទីផ្សារផ្ទាល់ (${activeSymbol})`,
    },
    {
      num: 2,
      done: stageFlags.agents,
      labelEn: 'Multi-Agent Technical, ICT/SMC, Macro & Risk Evaluation',
      labelKh: 'ការវាយតម្លៃដោយភ្នាក់ងារ Technical, ICT/SMC, Macro និងហានិភ័យ',
    },
    {
      num: 3,
      done: stageFlags.gate,
      labelEn: 'Institutional Confidence Gate & Stop-Loss Verification',
      labelKh: 'ច្រកត្រួតពិនិត្យភាពស៊ីសង្វាក់ និងសមាមាត្រ R:R ស្ថាប័ន',
    },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-2 sm:p-6 md:p-10 bg-black/85 backdrop-blur-md animate-fade-in">
      {/* Modal Card */}
      <div className="relative w-full max-w-4xl max-h-[92vh] flex flex-col rounded-2xl sm:rounded-3xl bg-[#090F0C] border border-[#00E59B]/40 shadow-[0_25px_60px_-15px_rgba(0,0,0,0.9),0_0_30px_rgba(0,229,155,0.2)] overflow-hidden">
        {/* Top Terminal Bar */}
        <div className="flex items-center justify-between px-3 sm:px-6 py-3 sm:py-4 border-b border-[#00E59B]/20 bg-[#050807]/90 gap-2">
          <div className="flex items-center gap-2 sm:gap-3 flex-wrap min-w-0">
            <div className="flex items-center gap-1.5 shrink-0">
              <span className="w-2.5 h-2.5 rounded-full bg-rose-500/80" />
              <span className="w-2.5 h-2.5 rounded-full bg-amber-500/80" />
              <span className="w-2.5 h-2.5 rounded-full bg-emerald-500/80" />
            </div>
            <div className="h-4 w-px bg-white/10 hidden sm:block" />
            <div className="flex items-center gap-1.5 min-w-0">
              <Bot className="w-4 h-4 text-[#00E59B] animate-pulse shrink-0" />
              <span className="font-mono text-[11px] sm:text-xs font-bold text-[#F5F8F6] truncate">
                ZYROX SYSTEM AI
              </span>
            </div>
            <span className="text-[9px] sm:text-[10px] font-mono px-2 py-0.5 rounded bg-[#00E59B]/15 text-[#39FFC0] border border-[#00E59B]/30 font-semibold flex items-center gap-1 shrink-0">
              <span className="w-1.5 h-1.5 rounded-full bg-[#00E59B] animate-ping" />
              LIVE TELEMETRY
            </span>
          </div>

          <button
            onClick={onClose}
            className="p-1.5 rounded-lg text-[#87938D] hover:text-[#F5F8F6] hover:bg-white/5 transition-colors cursor-pointer shrink-0"
            aria-label="Close modal"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body */}
        <div className="p-4 sm:p-6 overflow-y-auto space-y-5 sm:space-y-6">
          {/* Header Description */}
          <div>
            <h3 className="text-xl font-bold text-[#F5F8F6] flex items-center gap-2">
              <span>{isKhmer ? 'ដំណើរការវិភាគដោយប្រព័ន្ធ AI ផ្ទាល់' : 'Live Multi-Agent Consensus Analysis'}</span>
              <Sparkles className="w-4 h-4 text-[#00E59B]" />
            </h3>
            <p className="text-xs text-[#87938D] mt-1">
              {isKhmer
                ? 'ដំណើរការស្កេនទិន្នន័យទីផ្សារផ្ទាល់ពីម៉ាស៊ីនវិភាគ FastAPI Backend ដោយគ្មានទិន្នន័យក្លែងក្លាយ។'
                : 'Query live multi-agent consensus directly from the FastAPI market intelligence backend.'}
            </p>
          </div>

          {/* Symbol Selector & Action Bar */}
          <div className="flex flex-wrap items-center justify-between gap-4 p-3 rounded-2xl bg-[#050807] border border-[#00E59B]/20">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono text-[#87938D]">Asset:</span>
              {(['XAUUSD', 'BTCUSDT', 'EURUSD'] as const).map((sym) => (
                <button
                  key={sym}
                  onClick={() => {
                    setActiveSymbol(sym);
                    handleStartScan(sym);
                  }}
                  className={`px-3 py-1 text-xs font-mono font-semibold rounded-lg transition-all cursor-pointer ${
                    activeSymbol === sym
                      ? 'bg-[#00E59B] text-[#050807] shadow-[0_0_10px_rgba(0,229,155,0.3)] font-bold'
                      : 'text-[#87938D] hover:text-[#F5F8F6]'
                  }`}
                >
                  {sym}
                </button>
              ))}
            </div>

            <button
              onClick={() => handleStartScan(activeSymbol)}
              disabled={isScanning}
              className={`flex items-center gap-2 px-5 py-2 rounded-xl text-xs font-mono font-bold transition-all cursor-pointer ${
                isScanning
                  ? 'bg-emerald-500/20 text-[#39FFC0] cursor-not-allowed'
                  : 'bg-gradient-to-r from-[#00E59B] to-[#39FFC0] text-[#050807] hover:brightness-110 shadow-[0_0_20px_rgba(0,229,155,0.4)]'
              }`}
            >
              {isScanning ? (
                <>
                  <Activity className="w-4 h-4 animate-spin" />
                  <span>{isKhmer ? 'កំពុងស្កេន AI...' : 'Querying Backend...'}</span>
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 fill-current" />
                  <span>{isKhmer ? 'ស្កេនទិន្នន័យ AI ផ្ទាល់' : 'Run Live Consensus Scan'}</span>
                </>
              )}
            </button>
          </div>

          {/* Live Agents Telemetry Grid */}
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs font-mono text-[#87938D]">
              <span className="uppercase tracking-wider flex items-center gap-2">
                <Cpu className="w-3.5 h-3.5 text-[#00E59B]" />
                {scanResult?.agents.length
                  ? `Live Agents Quorum (${scanResult.agents.length} Active)`
                  : 'Live Multi-Agent Quorum'}
              </span>
              {scanResult?.verifiedPrice != null && (
                <span className="text-[#39FFC0] font-semibold">
                  {scanResult.symbol}: ${scanResult.verifiedPrice.toFixed(activeSymbol === 'EURUSD' ? 5 : 2)}
                </span>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
              {(scanResult?.agents || []).map((ag) => (
                <div
                  key={ag.id}
                  className="p-2.5 rounded-xl bg-[#050807] border border-[#00E59B]/20 flex flex-col justify-between gap-1 text-xs font-mono"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[#F5F8F6] font-semibold truncate">{ag.name}</span>
                    <span className="text-[10px] text-[#00E59B] shrink-0">{ag.bias}</span>
                  </div>
                  <div className="flex items-center justify-between text-[10px] text-[#87938D]">
                    <span>{ag.status}</span>
                    <span>{ag.confidence != null ? `${ag.confidence}%` : '--'}</span>
                  </div>
                </div>
              ))}
              {!isScanning && (!scanResult || scanResult.agents.length === 0) && !scanError && (
                <div className="sm:col-span-2 lg:col-span-4 p-3 rounded-xl bg-[#050807] border border-white/10 text-xs font-mono text-[#87938D]">
                  {isKhmer
                    ? 'ចុចប៊ូតុងស្កេនដើម្បីទាញយកទិន្នន័យភ្នាក់ងារ AI ផ្ទាល់។'
                    : 'Click Run Live Consensus Scan to inspect live agent quorum telemetry.'}
                </div>
              )}
            </div>
          </div>

          {/* Live Execution Pipeline State */}
          <div className="space-y-2">
            <span className="text-xs font-mono uppercase tracking-wider text-[#87938D] block">
              Execution Pipeline
            </span>
            <div className="space-y-1.5 font-mono text-xs">
              {pipelineStages.map((st) => (
                <div
                  key={st.num}
                  className={`flex items-center gap-3 p-2.5 rounded-xl border transition-all ${
                    st.done
                      ? 'bg-[#00E59B]/10 border-[#00E59B]/30 text-[#F5F8F6]'
                      : isScanning
                      ? 'bg-cyan-500/10 border-cyan-500/30 text-cyan-200'
                      : 'bg-[#050807]/40 border-white/5 text-[#87938D]'
                  }`}
                >
                  <div
                    className={`w-6 h-6 rounded-full flex items-center justify-center text-[11px] font-bold ${
                      st.done ? 'bg-[#00E59B] text-[#050807]' : 'bg-white/10 text-[#87938D]'
                    }`}
                  >
                    {st.num}
                  </div>
                  <span className="flex-1">{isKhmer ? st.labelKh : st.labelEn}</span>
                  {st.done && <CheckCircle2 className="w-4 h-4 text-[#00E59B]" />}
                </div>
              ))}
            </div>
          </div>

          {/* Honest Live Error State */}
          {scanError && (
            <div className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-between gap-3 text-xs text-amber-200">
              <div className="flex items-center gap-2.5">
                <AlertCircle className="w-5 h-5 text-amber-400 shrink-0" />
                <span>
                  {isKhmer
                    ? `មិនអាចភ្ជាប់ទៅប្រព័ន្ធវិភាគផ្ទាល់ (${scanError})`
                    : `Live backend analysis unavailable (${scanError}). No synthetic signal is generated.`}
                </span>
              </div>
            </div>
          )}

          {/* Live Backend Result Box */}
          {scanResult && !scanError && (
            <div
              className={`p-4 rounded-2xl border flex flex-wrap items-center justify-between gap-4 ${
                scanResult.gatePassed
                  ? 'bg-gradient-to-r from-[#00E59B]/20 via-[#00B981]/15 to-transparent border-[#00E59B]/50 shadow-[0_0_25px_rgba(0,229,155,0.2)]'
                  : 'bg-[#050807] border-[#00E59B]/30'
              }`}
            >
              <div className="space-y-1 max-w-xl">
                <span className="text-[10px] font-mono uppercase tracking-widest text-[#39FFC0] flex items-center gap-1.5 font-bold">
                  {scanResult.gatePassed ? (
                    <>
                      <CheckCircle2 className="w-3.5 h-3.5 text-[#00E59B]" />
                      <span>{isKhmer ? 'សញ្ញាត្រូវបានអនុម័តដោយ AI' : 'CONSENSUS GATE APPROVED'}</span>
                    </>
                  ) : (
                    <span>{`● LIVE GATE: ${scanResult.setupStatus} (${scanResult.decision})`}</span>
                  )}
                  {` · Score ${scanResult.confluenceScore}/100`}
                </span>
                <span className="text-sm font-bold text-[#F5F8F6] block">
                  {scanResult.symbol} · {scanResult.decision}
                  {scanResult.entryPrice != null &&
                  scanResult.stopLoss != null &&
                  scanResult.takeProfit1 != null
                    ? ` | Entry ${scanResult.entryPrice} · SL ${scanResult.stopLoss} · TP1 ${scanResult.takeProfit1}`
                    : ''}
                </span>
                <p className="text-xs text-[#87938D]">{scanResult.summary}</p>
              </div>
              <div className="flex items-center gap-3">
                <a
                  href="/dashboard/"
                  className="px-4 py-2 rounded-xl bg-[#00E59B] hover:bg-[#39FFC0] text-[#050807] text-xs font-mono font-bold shadow-[0_0_15px_rgba(0,229,155,0.4)] flex items-center gap-1.5 transition-all cursor-pointer"
                >
                  <Terminal className="w-3.5 h-3.5" />
                  <span>{isKhmer ? 'បើកមើលក្នុង Terminal' : 'Open in Terminal'}</span>
                  <ExternalLink className="w-3.5 h-3.5" />
                </a>
              </div>
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="px-6 py-3.5 bg-[#050807] border-t border-[#00E59B]/15 flex items-center justify-between text-xs font-mono text-[#87938D]">
          <span className="flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-[#00E59B]" />
            <span>FastAPI Unified Host & AI Consensus Core</span>
          </span>
          <div className="flex items-center gap-3">
            <a
              href="/dashboard/"
              className="text-[#39FFC0] hover:underline flex items-center gap-1"
            >
              <span>{isKhmer ? 'ផ្ទាំង Web Terminal ពេញលេញ' : 'Full Web Terminal'}</span>
              <ChevronRight className="w-3 h-3" />
            </a>
            <button
              onClick={onClose}
              className="px-4 py-1.5 rounded-lg bg-white/5 hover:bg-white/10 text-[#F5F8F6] transition-colors cursor-pointer"
            >
              {t.modal.close}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

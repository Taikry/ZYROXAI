import React, { useEffect, useMemo, useState } from 'react';
import { DEFAULT_SUBSCRIPTION_PLANS, SubscriptionPlanItem } from '../data/plans';
import { useLanguage } from '../hooks/useLanguage';
import {
  Check,
  X as XIcon,
  QrCode,
  Sparkles,
  ShieldCheck,
  ArrowRight,
  Crown,
  Zap,
} from 'lucide-react';

interface PricingSectionProps {
  onSelectPlan: (planId: string, isFree: boolean) => void;
}

type BillingFilter = 'monthly' | 'yearly' | 'all';

export const PricingSection: React.FC<PricingSectionProps> = ({ onSelectPlan }) => {
  const { isKhmer, t } = useLanguage();
  const [filter, setFilter] = useState<BillingFilter>('monthly');
  const [plans, setPlans] = useState<SubscriptionPlanItem[]>(DEFAULT_SUBSCRIPTION_PLANS);
  const [khqrOnline, setKhqrOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let cancelled = false;

    const loadBillingInfo = async () => {
      try {
        const [plansRes, statusRes] = await Promise.all([
          fetch('/api/v1/payments/plans').catch(() => null),
          fetch('/api/v1/payments/status').catch(() => null),
        ]);

        if (!cancelled && statusRes && statusRes.ok) {
          const statusJson = await statusRes.json();
          setKhqrOnline(Boolean(statusJson?.checkout_available));
        }

        if (!cancelled && plansRes && plansRes.ok) {
          const data = await plansRes.json();
          if (Array.isArray(data?.plans) && data.plans.length > 0) {
            const fallbackMap = new Map(DEFAULT_SUBSCRIPTION_PLANS.map((p) => [p.id, p]));
            const merged: SubscriptionPlanItem[] = data.plans.map((apiPlan: any) => {
              const fb = fallbackMap.get(apiPlan.id);
              const interval =
                apiPlan.billing_interval === 'yearly' || apiPlan.billing_interval === 'trial'
                  ? apiPlan.billing_interval
                  : 'monthly';
              return {
                id: apiPlan.id,
                name_en: apiPlan.name_en || fb?.name_en || apiPlan.id,
                name_kh: apiPlan.name_kh || fb?.name_kh || apiPlan.name_en || apiPlan.id,
                description_en: fb?.description_en || apiPlan.description || '',
                description_kh: fb?.description_kh || fb?.description_en || '',
                amount: Number(apiPlan.amount ?? fb?.amount ?? 0),
                currency: apiPlan.currency || 'USD',
                billing_interval: interval,
                badge_en: fb?.badge_en,
                badge_kh: fb?.badge_kh,
                featured: fb?.featured ?? apiPlan.id === 'pro',
                savings_en: fb?.savings_en,
                savings_kh: fb?.savings_kh,
                features: {
                  max_ai_scans_per_day: Number(apiPlan.features?.max_ai_scans_per_day ?? fb?.features.max_ai_scans_per_day ?? 10),
                  max_deep_analysis_per_day: Number(apiPlan.features?.max_deep_analysis_per_day ?? fb?.features.max_deep_analysis_per_day ?? 3),
                  signal_alerts_target_min_per_day: Number(apiPlan.features?.signal_alerts_target_min_per_day ?? fb?.features.signal_alerts_target_min_per_day ?? 2),
                  max_signal_alerts_per_day: Number(apiPlan.features?.max_signal_alerts_per_day ?? fb?.features.max_signal_alerts_per_day ?? 4),
                  max_watchlists: Number(apiPlan.features?.max_watchlists ?? fb?.features.max_watchlists ?? 5),
                  backtesting_enabled: Boolean(apiPlan.features?.backtesting_enabled ?? fb?.features.backtesting_enabled ?? false),
                  telegram_alerts_enabled: Boolean(apiPlan.features?.telegram_alerts_enabled ?? fb?.features.telegram_alerts_enabled ?? true),
                  agent_debate_enabled: Boolean(apiPlan.features?.agent_debate_enabled ?? fb?.features.agent_debate_enabled ?? false),
                },
              };
            });
            setPlans(merged);
          }
        }
      } catch {
        // Keep static DEFAULT_SUBSCRIPTION_PLANS fallback cleanly
      }
    };

    loadBillingInfo();
    return () => {
      cancelled = true;
    };
  }, []);

  const visiblePlans = useMemo(() => {
    if (filter === 'all') return plans;
    return plans.filter((p) => p.billing_interval === 'trial' || p.billing_interval === filter);
  }, [filter, plans]);

  const intervalLabel = (plan: SubscriptionPlanItem) => {
    if (plan.billing_interval === 'trial') return isKhmer ? '១៤ ថ្ងៃ' : '14 days';
    if (plan.billing_interval === 'yearly') return isKhmer ? 'ឆ្នាំ' : 'year';
    return isKhmer ? 'ខែ' : 'month';
  };

  return (
    <section id="pricing" className="py-24 relative bg-[#070D0B] border-t border-[#00E59B]/15 overflow-hidden">
      {/* Ambient emerald spotlight */}
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[780px] h-[420px] bg-[#00E59B]/8 rounded-full blur-[150px] pointer-events-none" />

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 relative z-10">
        {/* Section Header */}
        <div className="text-center max-w-3xl mx-auto mb-10">
          <div className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-[#00E59B]/10 border border-[#00E59B]/30 text-[#00E59B] text-xs font-mono font-semibold uppercase tracking-wider mb-3">
            <Crown className="w-3.5 h-3.5 text-[#39FFC0]" />
            <span>{t.pricing.badge}</span>
          </div>
          <h2 className="text-3xl sm:text-4xl md:text-5xl font-extrabold text-[#F5F8F6] tracking-tight">
            {t.pricing.title}
          </h2>
          <p className="mt-4 text-sm sm:text-base text-[#87938D] leading-relaxed">
            {t.pricing.subtitle}
          </p>

          {/* Bakong KHQR Live Payment Strip */}
          <div className="mt-5 inline-flex flex-wrap items-center justify-center gap-2.5 px-4 py-2 rounded-2xl bg-[#090F0C] border border-[#00E59B]/25 text-xs">
            <QrCode className="w-4 h-4 text-[#39FFC0]" />
            <span className="font-semibold text-[#F5F8F6]">
              {isKhmer ? 'ទូទាត់តាម Bakong KHQR ភ្លាមៗ' : 'Instant Bakong KHQR Checkout'}
            </span>
            <span className="text-[#87938D]">·</span>
            <span className="text-[#87938D]">
              {isKhmer ? 'គាំទ្រ Bakong, ABA, ACLEDA, Wing & ធនាគារកម្ពុជា' : 'Bakong, ABA, ACLEDA, Wing & all KHQR banks'}
            </span>
            {khqrOnline !== null && (
              <span
                className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-[10px] font-mono font-bold ${
                  khqrOnline
                    ? 'bg-[#00E59B]/15 text-[#39FFC0] border border-[#00E59B]/35'
                    : 'bg-amber-500/15 text-amber-300 border border-amber-500/35'
                }`}
              >
                <span className={`w-1.5 h-1.5 rounded-full ${khqrOnline ? 'bg-[#00E59B] animate-pulse' : 'bg-amber-400'}`} />
                {khqrOnline ? (isKhmer ? 'KHQR ដំណើរការ' : 'KHQR LIVE') : (isKhmer ? 'កំពុងត្រៀម' : 'SETUP')}
              </span>
            )}
          </div>
        </div>

        {/* Billing Interval Switcher */}
        <div className="flex items-center justify-center gap-2 mb-12 flex-wrap">
          <div className="inline-flex p-1.5 rounded-2xl bg-[#090F0C] border border-[#00E59B]/20 shadow-lg">
            <button
              type="button"
              onClick={() => setFilter('monthly')}
              className={`px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all cursor-pointer ${
                filter === 'monthly'
                  ? 'bg-[#00E59B] text-[#050807] shadow-[0_0_20px_rgba(0,229,155,0.35)]'
                  : 'text-[#87938D] hover:text-[#F5F8F6]'
              }`}
            >
              {t.pricing.monthlyTab}
            </button>
            <button
              type="button"
              onClick={() => setFilter('yearly')}
              className={`px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all cursor-pointer flex items-center gap-1.5 ${
                filter === 'yearly'
                  ? 'bg-[#00E59B] text-[#050807] shadow-[0_0_20px_rgba(0,229,155,0.35)]'
                  : 'text-[#87938D] hover:text-[#F5F8F6]'
              }`}
            >
              <span>{t.pricing.yearlyTab}</span>
              <span
                className={`px-1.5 py-0.5 rounded text-[10px] ${
                  filter === 'yearly'
                    ? 'bg-[#050807]/20 text-[#050807]'
                    : 'bg-[#00E59B]/15 text-[#39FFC0]'
                }`}
              >
                -20%
              </span>
            </button>
            <button
              type="button"
              onClick={() => setFilter('all')}
              className={`px-4 py-2 rounded-xl text-xs font-mono font-bold transition-all cursor-pointer ${
                filter === 'all'
                  ? 'bg-[#00E59B] text-[#050807] shadow-[0_0_20px_rgba(0,229,155,0.35)]'
                  : 'text-[#87938D] hover:text-[#F5F8F6]'
              }`}
            >
              {t.pricing.allTab} ({plans.length})
            </button>
          </div>
        </div>

        {/* Plan Cards Grid */}
        <div
          className={`grid gap-6 ${
            visiblePlans.length <= 3
              ? 'grid-cols-1 md:grid-cols-3'
              : 'grid-cols-1 md:grid-cols-2 xl:grid-cols-4'
          }`}
        >
          {visiblePlans.map((plan) => {
            const isFree = plan.amount <= 0;
            const badgeText = isKhmer ? plan.badge_kh : plan.badge_en;
            const titleText = isKhmer ? plan.name_kh : plan.name_en;
            const descText = isKhmer ? plan.description_kh : plan.description_en;
            const savingsText = isKhmer ? plan.savings_kh : plan.savings_en;
            const f = plan.features;

            return (
              <article
                key={plan.id}
                className={`relative rounded-2xl p-6 flex flex-col justify-between transition-all duration-300 ${
                  plan.featured
                    ? 'bg-gradient-to-b from-[#0E1E17] to-[#090F0C] border-2 border-[#00E59B] shadow-[0_0_40px_rgba(0,229,155,0.16)]'
                    : 'bg-[#090F0C] border border-[#00E59B]/20 hover:border-[#00E59B]/50'
                }`}
              >
                <div>
                  {/* Title + Badge */}
                  <div className="flex items-start justify-between gap-2 mb-3">
                    <h3 className="text-lg font-extrabold text-[#F5F8F6] leading-snug">
                      {titleText}
                    </h3>
                    {badgeText && (
                      <span
                        className={`shrink-0 px-2.5 py-1 rounded-full text-[10px] font-mono font-bold uppercase tracking-wider ${
                          plan.featured
                            ? 'bg-[#00E59B] text-[#050807]'
                            : 'bg-[#00E59B]/10 text-[#39FFC0] border border-[#00E59B]/25'
                        }`}
                      >
                        {badgeText}
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-[#87938D] min-h-[38px] leading-relaxed">
                    {descText}
                  </p>

                  {/* Price Block */}
                  <div className="my-5 pb-5 border-b border-white/10">
                    <div className="flex items-baseline gap-1.5">
                      <span className="text-4xl font-extrabold text-white tracking-tight">
                        ${Number.isInteger(plan.amount) ? plan.amount : plan.amount.toFixed(2)}
                      </span>
                      <span className="text-xs font-mono text-[#87938D]">
                        {plan.currency} / {intervalLabel(plan)}
                      </span>
                    </div>
                    {savingsText && (
                      <div className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-mono text-[#39FFC0]">
                        <Sparkles className="w-3 h-3" />
                        <span>{savingsText}</span>
                      </div>
                    )}
                  </div>

                  {/* Feature List */}
                  <ul className="space-y-2.5 mb-6 text-xs text-[#D1E5DB]">
                    <li className="flex items-center gap-2.5">
                      <Check className="w-4 h-4 text-[#00E59B] shrink-0" />
                      <span>
                        <strong>{f.max_ai_scans_per_day}</strong>{' '}
                        {isKhmer ? 'ស្កេន AI / ថ្ងៃ' : 'Daily AI Scans'}
                      </span>
                    </li>
                    <li className="flex items-center gap-2.5">
                      <Check className="w-4 h-4 text-[#00E59B] shrink-0" />
                      <span>
                        <strong>{f.max_deep_analysis_per_day}</strong>{' '}
                        {isKhmer ? 'វិភាគស៊ីជម្រៅពហុភ្នាក់ងារ / ថ្ងៃ' : 'Deep Multi-Agent Analyses / day'}
                      </span>
                    </li>
                    <li className="flex items-center gap-2.5">
                      <Check className="w-4 h-4 text-[#00E59B] shrink-0" />
                      <span>
                        <strong>
                          {f.signal_alerts_target_min_per_day}–{f.max_signal_alerts_per_day}
                        </strong>{' '}
                        {isKhmer ? 'សញ្ញា Telegram គោលដៅ / ថ្ងៃ' : 'Approved Telegram signals / day'}
                      </span>
                    </li>
                    <li className="flex items-center gap-2.5">
                      <Check className="w-4 h-4 text-[#00E59B] shrink-0" />
                      <span>
                        <strong>{f.max_watchlists}</strong>{' '}
                        {isKhmer ? 'បញ្ជីតាមដានផ្ទាល់ខ្លួន' : 'Custom Watchlists'}
                      </span>
                    </li>
                    <li className="flex items-center gap-2.5">
                      {f.backtesting_enabled ? (
                        <Check className="w-4 h-4 text-[#00E59B] shrink-0" />
                      ) : (
                        <XIcon className="w-4 h-4 text-[#87938D]/50 shrink-0" />
                      )}
                      <span className={f.backtesting_enabled ? '' : 'text-[#87938D]/70'}>
                        {isKhmer ? 'ម៉ាស៊ីន Backtester យុទ្ធសាស្ត្រ' : 'Walk-Forward Backtester'}
                      </span>
                    </li>
                    <li className="flex items-center gap-2.5">
                      {f.agent_debate_enabled ? (
                        <Check className="w-4 h-4 text-[#00E59B] shrink-0" />
                      ) : (
                        <XIcon className="w-4 h-4 text-[#87938D]/50 shrink-0" />
                      )}
                      <span className={f.agent_debate_enabled ? '' : 'text-[#87938D]/70'}>
                        {isKhmer ? 'ការជជែកវិភាគ Multi-Agent Debate' : 'Multi-Agent Adversarial Debate'}
                      </span>
                    </li>
                  </ul>
                </div>

                {/* Action Button */}
                <button
                  type="button"
                  onClick={() => onSelectPlan(plan.id, isFree)}
                  className={`w-full py-3 px-4 rounded-xl text-xs font-mono font-bold flex items-center justify-center gap-2 transition-all cursor-pointer ${
                    plan.featured || isFree
                      ? 'bg-gradient-to-r from-[#00E59B] to-[#39FFC0] text-[#050807] shadow-[0_0_24px_rgba(0,229,155,0.3)] hover:brightness-110'
                      : 'bg-white/5 hover:bg-[#00E59B]/15 text-[#F5F8F6] hover:text-[#39FFC0] border border-[#00E59B]/30 hover:border-[#00E59B]'
                  }`}
                >
                  {isFree ? (
                    <>
                      <Zap className="w-4 h-4" />
                      <span>{t.pricing.ctaTrial}</span>
                    </>
                  ) : (
                    <>
                      <QrCode className="w-4 h-4" />
                      <span>{t.pricing.ctaSubscribe}</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </>
                  )}
                </button>
              </article>
            );
          })}
        </div>

        {/* Footer Billing Link & Disclaimer */}
        <div className="mt-10 flex flex-col items-center gap-4 text-center">
          <a
            href="/billing"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#090F0C] border border-[#00E59B]/30 hover:border-[#00E59B] text-xs font-mono font-semibold text-[#39FFC0] hover:bg-[#00E59B]/10 transition-all"
          >
            <ShieldCheck className="w-4 h-4" />
            <span>{t.pricing.manageBilling}</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </a>
          <p className="max-w-2xl text-[11px] text-[#87938D] leading-relaxed">
            {t.pricing.footnote}
          </p>
        </div>
      </div>
    </section>
  );
};

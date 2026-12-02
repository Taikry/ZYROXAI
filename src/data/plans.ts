export interface SubscriptionPlanFeatures {
  max_ai_scans_per_day: number;
  max_deep_analysis_per_day: number;
  signal_alerts_target_min_per_day: number;
  max_signal_alerts_per_day: number;
  max_watchlists: number;
  backtesting_enabled: boolean;
  telegram_alerts_enabled: boolean;
  agent_debate_enabled: boolean;
}

export interface SubscriptionPlanItem {
  id: string;
  name_en: string;
  name_kh: string;
  description_en: string;
  description_kh: string;
  amount: number;
  currency: string;
  billing_interval: 'trial' | 'monthly' | 'yearly';
  badge_en?: string;
  badge_kh?: string;
  featured?: boolean;
  savings_en?: string;
  savings_kh?: string;
  features: SubscriptionPlanFeatures;
}

export const DEFAULT_SUBSCRIPTION_PLANS: SubscriptionPlanItem[] = [
  {
    id: 'free_trial',
    name_en: '14-Day Free Trial',
    name_kh: 'សាកល្បងឥតគិតថ្លៃ ១៤ ថ្ងៃ',
    description_en: 'Full terminal preview and real paper-trading engine with zero card required.',
    description_kh: 'ចូលប្រើផ្ទាំងវិភាគ និងប្រព័ន្ធសាកល្បងជួញដូរពេញលេញ ដោយមិនចាំបាច់មានកាតធនាគារ។',
    amount: 0,
    currency: 'USD',
    billing_interval: 'trial',
    badge_en: 'FREE TRIAL',
    badge_kh: 'សាកល្បង',
    features: {
      max_ai_scans_per_day: 10,
      max_deep_analysis_per_day: 3,
      signal_alerts_target_min_per_day: 2,
      max_signal_alerts_per_day: 4,
      max_watchlists: 5,
      backtesting_enabled: false,
      telegram_alerts_enabled: true,
      agent_debate_enabled: false,
    },
  },
  {
    id: 'starter',
    name_en: 'Starter Trader',
    name_kh: 'កញ្ចប់ Starter',
    description_en: 'Essential AI confluence scanning, walk-forward backtesting, and daily Telegram alerts.',
    description_kh: 'ការស្កេន AI សំខាន់ៗ ការសាកល្បងយុទ្ធសាស្ត្រ Backtest និងសញ្ញា Telegram ប្រចាំថ្ងៃ។',
    amount: 9,
    currency: 'USD',
    billing_interval: 'monthly',
    badge_en: 'ENTRY TIER',
    badge_kh: 'ចាប់ផ្តើម',
    features: {
      max_ai_scans_per_day: 25,
      max_deep_analysis_per_day: 8,
      signal_alerts_target_min_per_day: 3,
      max_signal_alerts_per_day: 6,
      max_watchlists: 12,
      backtesting_enabled: true,
      telegram_alerts_enabled: true,
      agent_debate_enabled: false,
    },
  },
  {
    id: 'starter_yearly',
    name_en: 'Starter Annual',
    name_kh: 'កញ្ចប់ Starter ប្រចាំឆ្នាំ',
    description_en: 'Essential AI confluence suite billed annually (Save 20%) with expanded daily scans.',
    description_kh: 'កញ្ចប់ Starter ១ ឆ្នាំពេញ (សន្សំ ២០%) ជាមួយកូតាស្កេន AI បន្ថែមប្រចាំថ្ងៃ។',
    amount: 86,
    currency: 'USD',
    billing_interval: 'yearly',
    badge_en: 'SAVE 20%',
    badge_kh: 'សន្សំ ២០%',
    savings_en: '$7.17/mo effective · Save $22/yr',
    savings_kh: 'ស្មើ $7.17/ខែ · សន្សំ $22/ឆ្នាំ',
    features: {
      max_ai_scans_per_day: 30,
      max_deep_analysis_per_day: 10,
      signal_alerts_target_min_per_day: 3,
      max_signal_alerts_per_day: 6,
      max_watchlists: 15,
      backtesting_enabled: true,
      telegram_alerts_enabled: true,
      agent_debate_enabled: false,
    },
  },
  {
    id: 'pro',
    name_en: 'Pro Trader Tier',
    name_kh: 'កញ្ចប់ Pro Trader',
    description_en: 'Multi-agent adversarial debate, walk-forward backtester, and priority Telegram alerts.',
    description_kh: 'ការវិភាគជជែកដេញដោលរបស់ពហុភ្នាក់ងារ AI, Backtester និងសញ្ញា Telegram អាទិភាព។',
    amount: 29,
    currency: 'USD',
    billing_interval: 'monthly',
    badge_en: 'MOST POPULAR',
    badge_kh: 'ពេញនិយមបំផុត',
    featured: true,
    features: {
      max_ai_scans_per_day: 50,
      max_deep_analysis_per_day: 20,
      signal_alerts_target_min_per_day: 5,
      max_signal_alerts_per_day: 10,
      max_watchlists: 25,
      backtesting_enabled: true,
      telegram_alerts_enabled: true,
      agent_debate_enabled: true,
    },
  },
  {
    id: 'premium',
    name_en: 'Institutional Premium',
    name_kh: 'កញ្ចប់ Institutional Premium',
    description_en: 'High-volume desk quotas, dedicated webhook relay, and full multi-asset telemetry.',
    description_kh: 'កូតាវិភាគកម្រិតស្ថាប័ន ការភ្ជាប់ Webhook និងទិន្នន័យពហុទីផ្សារពេញលេញ។',
    amount: 79,
    currency: 'USD',
    billing_interval: 'monthly',
    badge_en: 'DESK / FUND',
    badge_kh: 'កម្រិតស្ថាប័ន',
    features: {
      max_ai_scans_per_day: 200,
      max_deep_analysis_per_day: 100,
      signal_alerts_target_min_per_day: 10,
      max_signal_alerts_per_day: 15,
      max_watchlists: 100,
      backtesting_enabled: true,
      telegram_alerts_enabled: true,
      agent_debate_enabled: true,
    },
  },
  {
    id: 'pro_yearly',
    name_en: 'Pro Trader Annual',
    name_kh: 'កញ្ចប់ Pro ប្រចាំឆ្នាំ',
    description_en: 'Full Pro Trader suite billed annually (Save 20%) with expanded daily quotas.',
    description_kh: 'កញ្ចប់ Pro ពេញ ១ ឆ្នាំ (សន្សំ ២០%) ជាមួយកូតាស្កេនប្រចាំថ្ងៃបន្ថែម។',
    amount: 278,
    currency: 'USD',
    billing_interval: 'yearly',
    badge_en: 'SAVE 20%',
    badge_kh: 'សន្សំ ២០%',
    featured: true,
    savings_en: '$23.17/mo effective · Save $70/yr',
    savings_kh: 'ស្មើ $23.17/ខែ · សន្សំ $70/ឆ្នាំ',
    features: {
      max_ai_scans_per_day: 60,
      max_deep_analysis_per_day: 25,
      signal_alerts_target_min_per_day: 5,
      max_signal_alerts_per_day: 10,
      max_watchlists: 35,
      backtesting_enabled: true,
      telegram_alerts_enabled: true,
      agent_debate_enabled: true,
    },
  },
  {
    id: 'premium_yearly',
    name_en: 'Institutional Annual',
    name_kh: 'កញ្ចប់ Institutional ប្រចាំឆ្នាំ',
    description_en: 'Full Institutional desk access billed annually (Save 20%) with priority desk quotas.',
    description_kh: 'កញ្ចប់ស្ថាប័នពេញ ១ ឆ្នាំ (សន្សំ ២០%) ជាមួយកូតាវិភាគខ្ពស់បំផុត។',
    amount: 758,
    currency: 'USD',
    billing_interval: 'yearly',
    badge_en: 'VIP ANNUAL',
    badge_kh: 'VIP ប្រចាំឆ្នាំ',
    savings_en: '$63.17/mo effective · Save $190/yr',
    savings_kh: 'ស្មើ $63.17/ខែ · សន្សំ $190/ឆ្នាំ',
    features: {
      max_ai_scans_per_day: 300,
      max_deep_analysis_per_day: 150,
      signal_alerts_target_min_per_day: 10,
      max_signal_alerts_per_day: 15,
      max_watchlists: 150,
      backtesting_enabled: true,
      telegram_alerts_enabled: true,
      agent_debate_enabled: true,
    },
  },
];

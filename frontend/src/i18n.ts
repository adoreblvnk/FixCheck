import type { LangCode } from './types'

export const LANGUAGES: { code: LangCode; label: string }[] = [
  { code: 'en', label: 'EN' },
  { code: 'zh', label: '中文' },
  { code: 'ms', label: 'MS' },
  { code: 'ta', label: 'TA' },
  { code: 'singlish', label: 'SINGLISH' },
]

export const UI_COPY: Record<
  LangCode,
  {
    subtitle: string
    photoLabel: string
    descLabel: string
    descPlaceholder: string
    runBtn: string
    runningBtn: string
  }
> = {
  en: {
    subtitle: 'DEVICE SAFETY TRIAGE // BOM // SO-101 KIOSK',
    photoLabel: 'CAPTURE OR UPLOAD DEVICE PHOTO',
    descLabel: 'FAULT DESCRIPTION',
    descPlaceholder: 'Describe LED blinks, noises, heat, or damage...',
    runBtn: 'RUN DIAGNOSTIC',
    runningBtn: 'ANALYZING...',
  },
  zh: {
    subtitle: '设备安全诊断 // 零件清单 // SO-101 自助维修站',
    photoLabel: '拍摄或上传故障设备照片',
    descLabel: '故障描述',
    descPlaceholder: '描述指示灯闪烁、异响、发热或电池鼓包...',
    runBtn: '开始诊断',
    runningBtn: '分析中...',
  },
  ms: {
    subtitle: 'SARINGAN KESELAMATAN // BOM // KIOSK SO-101',
    photoLabel: 'AMBIL ATAU MUAT NAIK FOTO PERANTI',
    descLabel: 'PENERANGAN KEROSAKAN',
    descPlaceholder: 'Terangkan lampu LED berkelip, bunyi, atau kerosakan...',
    runBtn: 'JALANKAN DIAGNOSIS',
    runningBtn: 'MENGANALISIS...',
  },
  ta: {
    subtitle: 'சாதன பாதுகாப்பு சோதனை // BOM // SO-101 கியோஸ்க்',
    photoLabel: 'சாதனத்தின் புகைப்படத்தை பதிவேற்றவும்',
    descLabel: 'பழுது விவரம்',
    descPlaceholder: 'LED ஒளிர்வு, சத்தம் அல்லது சேதத்தை விவரிக்கவும்...',
    runBtn: 'சோதனை செய்',
    runningBtn: 'ஆய்வு செய்கிறது...',
  },
  singlish: {
    subtitle: 'CHECK SAFE OR NOT // PARTS PRICE // SO-101 KIOSK',
    photoLabel: 'SNAP PHOTO OF SPOILT DEVICE',
    descLabel: 'WHAT HAPPENED LAH',
    descPlaceholder: 'E.g. Router blinking red LED lah, battery kembung...',
    runBtn: 'CHECK NOW',
    runningBtn: 'CHECKING...',
  },
}

export const DEMO_PRESETS: { label: string; text: string; lang: LangCode }[] = [
  {
    label: 'ROUTER RED LED',
    text: 'My home router got blinking red LED lah, cannot connect to internet',
    lang: 'singlish',
  },
  {
    label: 'SWOLLEN BATTERY',
    text: '我的笔记本电脑电池鼓包了，机身翘起来',
    lang: 'zh',
  },
  {
    label: 'BRICKED BOARD',
    text: 'Router is bricked in bootloop, needs JTAG reset jig at kiosk',
    lang: 'en',
  },
]

import type { Lang, WorkStatus } from '@lumiq/shared'

/** 界面固定文案。会被读者当作内容阅读的文字都放在 content/ 里。 */
export const messages = {
  zh: {
    htmlLang: 'zh-CN',
    siteName: 'LumiQ',
    nav: { works: '作品', posts: '文章', about: '关于', contact: '联系' },
    home: {
      cta: '联系',
      featured: '精选案例',
      latestPosts: '最新文章',
      products: '独立产品',
    },
    work: {
      visitProduct: '前往产品',
      download: '下载',
      repo: '代码',
      video: '演示',
      role: '本人角色',
      stack: '技术栈',
      status: '状态',
      results: '可验证结果',
      archivedNote: '这个项目已归档，不再维护。',
      all: '全部作品',
    },
    post: { sources: '原文来源', all: '全部文章' },
    status: { live: '在线', archived: '已归档', demo: '演示' } satisfies Record<WorkStatus, string>,
    langSwitch: 'EN',
    langSwitchTitle: 'Switch to English',
    skipToContent: '跳到正文',
  },
  en: {
    htmlLang: 'en',
    siteName: 'LumiQ',
    nav: { works: 'Work', posts: 'Writing', about: 'About', contact: 'Contact' },
    home: {
      cta: 'Get in touch',
      featured: 'Selected work',
      latestPosts: 'Latest writing',
      products: 'Products',
    },
    work: {
      visitProduct: 'Open the product',
      download: 'Download',
      repo: 'Code',
      video: 'Demo',
      role: 'My role',
      stack: 'Stack',
      status: 'Status',
      results: 'Verifiable results',
      archivedNote: 'This project is archived and no longer maintained.',
      all: 'All work',
    },
    post: { sources: 'Sources', all: 'All writing' },
    status: { live: 'Live', archived: 'Archived', demo: 'Demo' } satisfies Record<
      WorkStatus,
      string
    >,
    langSwitch: '中文',
    langSwitchTitle: '切换到中文',
    skipToContent: 'Skip to content',
  },
} as const

export type Messages = (typeof messages)[Lang]

export const messagesFor = (lang: Lang): Messages => messages[lang]

export function formatDate(iso: string, lang: Lang): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString(lang === 'zh' ? 'zh-CN' : 'en-US', {
    dateStyle: 'long',
    timeZone: 'UTC',
  })
}

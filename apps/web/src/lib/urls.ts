import { DEFAULT_LANG, type Lang, SITE_ORIGIN } from '@lumiq/shared'

/** 站内地址规则：中文在根路径，英文在 /en/ 下，全部以斜杠结尾。不含 fs，客户端组件也能用。 */
export function hrefFor(lang: Lang, ...segments: string[]): string {
  const prefix = lang === DEFAULT_LANG ? '' : `/${lang}`
  return `${prefix}/${segments
    .filter(Boolean)
    .map((s) => `${s}/`)
    .join('')}`
}

export const absoluteUrl = (lang: Lang, ...segments: string[]) =>
  `${SITE_ORIGIN}${hrefFor(lang, ...segments)}`

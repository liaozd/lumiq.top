import type { Lang } from '@lumiq/shared'
import { cache } from 'react'
import { hrefFor } from '@/lib/urls'
import {
  CONTENT_ROOT,
  type Content,
  type ItemType,
  itemsOf,
  type Loaded,
  libraryIn,
  loadContent,
  postsIn,
  worksIn,
} from './content'

/** 每次构建只读取一次 content/。 */
/** 没有内容的语言下，动态路由的占位 slug。文件名不能以下划线开头，所以不会和真实内容冲突。 */
export const EMPTY_SEGMENT = '_'

export const getContent = cache((): Content => loadContent(CONTENT_ROOT))

export interface StaticSlug {
  slug: string
}

/** 某语言下有内容的 slug；没有该语言版本时不生成页面。 */
export function staticSlugs(c: Content, lang: Lang, type: ItemType): StaticSlug[] {
  const items = itemsOf(c, lang, type)
  const slugs = items.filter((i) => i.lang === lang).map((i) => ({ slug: i.slug }))
  // 静态导出要求动态路由至少生成一页；该语言没有内容时用占位 slug 渲染 404
  return slugs.length ? slugs : [{ slug: EMPTY_SEGMENT }]
}

export function hasItem(c: Content, lang: Lang, type: ItemType, slug: string): boolean {
  const items = itemsOf(c, lang, type)
  return items.some((i) => i.lang === lang && i.slug === slug)
}

export function knownPaths(c: Content, lang: Lang): string[] {
  const paths = [hrefFor(lang)]
  for (const w of worksIn(c, lang)) paths.push(hrefFor(lang, 'works', w.slug))
  for (const p of postsIn(c, lang)) paths.push(hrefFor(lang, 'posts', p.slug))
  for (const l of libraryIn(c, lang)) paths.push(hrefFor(lang, 'library', l.slug))
  if (libraryIn(c, lang).length) paths.push(hrefFor(lang, 'library'))
  paths.push(hrefFor(lang, 'search'))
  for (const name of ['about', 'contact']) {
    if (c.pages[`${name}.${lang}`]) paths.push(hrefFor(lang, name))
  }
  return paths
}

export type { Content, Lang, Loaded }

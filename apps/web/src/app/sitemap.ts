import { type Lang, SITE_ORIGIN } from '@lumiq/shared'
import type { MetadataRoute } from 'next'
import { libraryIn, worksIn } from '@/lib/content'
import { getContent } from '@/lib/site'
import { hrefFor } from '@/lib/urls'

/** 站点地图只包含已发布的页面。 */
export const dynamic = 'force-static'
export default function sitemap(): MetadataRoute.Sitemap {
  const c = getContent()
  const langs: Lang[] = ['zh', 'en']
  const urls: MetadataRoute.Sitemap = []

  for (const lang of langs) {
    urls.push({ url: `${SITE_ORIGIN}${hrefFor(lang)}` })
    if (worksIn(c, lang).length) urls.push({ url: `${SITE_ORIGIN}${hrefFor(lang, 'works')}` })
    if (libraryIn(c, lang).length) urls.push({ url: `${SITE_ORIGIN}${hrefFor(lang, 'library')}` })
    for (const l of libraryIn(c, lang))
      urls.push({
        url: `${SITE_ORIGIN}${hrefFor(lang, 'library', l.slug)}`,
        lastModified: l.frontmatter.added,
      })
    urls.push({ url: `${SITE_ORIGIN}${hrefFor(lang, 'ask')}` })
    urls.push({ url: `${SITE_ORIGIN}${hrefFor(lang, 'search')}` })
    for (const w of worksIn(c, lang))
      urls.push({
        url: `${SITE_ORIGIN}${hrefFor(lang, 'works', w.slug)}`,
        lastModified: w.frontmatter.updated ?? w.frontmatter.date,
      })
    if (c.pages[`about.${lang}`]) urls.push({ url: `${SITE_ORIGIN}${hrefFor(lang, 'about')}` })
  }
  return urls
}

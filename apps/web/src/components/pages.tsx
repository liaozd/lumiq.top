import type { Lang } from '@lumiq/shared'
import Link from 'next/link'
import { MDXRemote } from 'next-mdx-remote/rsc'
import {
  featuredWorks,
  findLibrary,
  findPage,
  liveWorksWithSite,
  postsIn,
  worksIn,
} from '@/lib/content'
import { formatDate, messagesFor } from '@/lib/messages'
import { getContent } from '@/lib/site'
import { hrefFor } from '@/lib/urls'
import { ContactForm } from './contact-form'
import { mdxComponents } from './mdx'
import { Card, CardList, DateLine, PageTitle } from './ui'

interface PageProps {
  lang: Lang
}

interface SlugProps extends PageProps {
  slug: string
}

/** 首页：能力主张、证据、联系入口、精选案例、最新文章、独立产品。 */
export function HomePage({ lang }: PageProps) {
  const c = getContent()
  const t = messagesFor(lang)
  const hero = findPage(c, 'home', lang)
  const contact = findPage(c, 'contact', lang)

  return (
    <div className="flex flex-col gap-12">
      <section>
        <h1 className="text-4xl font-semibold leading-tight">{hero?.frontmatter.title}</h1>
        <p className="mt-4 text-lg text-ink-muted">{hero?.frontmatter.summary}</p>
        {contact && (
          <p className="mt-6">
            <Link href={hrefFor(lang, 'contact')} className="button button-invert">
              {t.home.cta}
            </Link>
          </p>
        )}
      </section>

      <section aria-label={t.home.featured}>
        <h2 className="mb-4 text-xl font-semibold">{t.home.featured}</h2>
        <CardList>
          {featuredWorks(c, lang).map((w) => (
            <WorkCard key={w.slug} c={c} lang={lang} slug={w.slug} />
          ))}
        </CardList>
      </section>

      <section aria-label={t.home.latestPosts}>
        <h2 className="mb-4 text-xl font-semibold">{t.home.latestPosts}</h2>
        <CardList>
          {postsIn(c, lang)
            .slice(0, 3)
            .map((p) => (
              <Card
                key={p.slug}
                href={hrefFor(lang, 'posts', p.slug)}
                title={p.frontmatter.title}
                summary={p.frontmatter.summary}
                meta={<DateLine iso={p.frontmatter.date} lang={lang} />}
              />
            ))}
        </CardList>
      </section>

      <section aria-label={t.home.products}>
        <h2 className="mb-4 text-xl font-semibold">{t.home.products}</h2>
        <ul className="grid gap-2">
          {liveWorksWithSite(c, lang).map((w) => (
            <li key={w.slug}>
              <a href={w.frontmatter.links.product} target="_blank" rel="noopener noreferrer">
                {w.frontmatter.title}
              </a>
            </li>
          ))}
        </ul>
      </section>
    </div>
  )
}

function WorkCard({
  c,
  lang,
  slug,
}: {
  c: ReturnType<typeof getContent>
  lang: Lang
  slug: string
}) {
  const w = worksIn(c, lang).find((x) => x.slug === slug)
  if (!w) return null
  const t = messagesFor(lang)
  return (
    <Card
      href={hrefFor(lang, 'works', w.slug)}
      title={w.frontmatter.title}
      summary={w.frontmatter.summary}
      meta={
        <>
          {t.status[w.frontmatter.status]} · <DateLine iso={w.frontmatter.date} lang={lang} />
        </>
      }
    />
  )
}

export function WorksPage({ lang }: PageProps) {
  const c = getContent()
  const t = messagesFor(lang)
  return (
    <>
      <PageTitle title={t.work.all} />
      <CardList>
        {worksIn(c, lang).map((w) => (
          <WorkCard key={w.slug} c={c} lang={lang} slug={w.slug} />
        ))}
      </CardList>
    </>
  )
}

/** 案例页：先给事实和入口，再是六段正文。 */
export function WorkPage({ lang, slug }: SlugProps) {
  const c = getContent()
  const w = worksIn(c, lang).find((x) => x.slug === slug)
  if (!w) return null
  const t = messagesFor(lang)
  const f = w.frontmatter

  return (
    <>
      <PageTitle title={f.title} summary={f.summary} />
      <dl className="mb-6 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-sm">
        <dt className="text-ink-muted">{t.work.status}</dt>
        <dd>
          {t.status[f.status]}
          {f.status === 'archived' && ` · ${t.work.archivedNote}`}
        </dd>
        <dt className="text-ink-muted">{t.work.role}</dt>
        <dd>{f.role}</dd>
        <dt className="text-ink-muted">{t.work.stack}</dt>
        <dd>{f.stack.join(' / ')}</dd>
        <dt className="text-ink-muted">{lang === 'zh' ? '日期' : 'Date'}</dt>
        <dd>
          <DateLine iso={f.date} lang={lang} />
        </dd>
      </dl>

      {/* 产品有站点时只外链；没有站点时提供下载入口 */}
      <p className="mb-8 flex flex-wrap gap-3">
        {f.links.product && (
          <a
            href={f.links.product}
            target="_blank"
            rel="noopener noreferrer"
            className="button button-invert"
          >
            {t.work.visitProduct}
          </a>
        )}
        {!f.links.product && f.download && (
          <a href={f.download} className="button button-invert">
            {t.work.download}
          </a>
        )}
        {f.links.repo && (
          <a href={f.links.repo} target="_blank" rel="noopener noreferrer" className="button">
            {t.work.repo}
          </a>
        )}
        {f.links.video && (
          <a href={f.links.video} target="_blank" rel="noopener noreferrer" className="button">
            {t.work.video}
          </a>
        )}
      </p>

      <div className="prose">
        <MDXRemote source={w.body} components={mdxComponents(lang)} />
      </div>
    </>
  )
}

export function PostsPage({ lang }: PageProps) {
  const c = getContent()
  const t = messagesFor(lang)
  return (
    <>
      <PageTitle title={t.post.all} />
      <CardList>
        {postsIn(c, lang).map((p) => (
          <Card
            key={p.slug}
            href={hrefFor(lang, 'posts', p.slug)}
            title={p.frontmatter.title}
            summary={p.frontmatter.summary}
            meta={<DateLine iso={p.frontmatter.date} lang={lang} />}
          />
        ))}
      </CardList>
    </>
  )
}

export function PostPage({ lang, slug }: SlugProps) {
  const c = getContent()
  const p = postsIn(c, lang).find((x) => x.slug === slug)
  if (!p) return null
  const t = messagesFor(lang)
  return (
    <>
      <PageTitle title={p.frontmatter.title} summary={p.frontmatter.summary} />
      <p className="mb-8 text-sm text-ink-muted">
        <DateLine iso={p.frontmatter.date} lang={lang} />
      </p>
      <div className="prose">
        <MDXRemote source={p.body} components={mdxComponents(lang)} />
      </div>
      {p.frontmatter.source.length > 0 && (
        <section className="mt-10 border-t border-line pt-6 text-sm" aria-label={t.post.sources}>
          <h2 className="mb-2 font-semibold">{t.post.sources}</h2>
          <ul className="grid gap-1">
            {p.frontmatter.source.map((s) => (
              <li key={s.url}>
                <a href={s.url} target="_blank" rel="noopener noreferrer">
                  {s.title}
                </a>
              </li>
            ))}
          </ul>
        </section>
      )}
    </>
  )
}

/** 关于、联系这类单页。联系页的邮箱是页面上唯一的联系渠道。 */
export function SimplePage({ lang, slug }: SlugProps) {
  const page = findPage(getContent(), slug, lang)
  if (!page) return null
  return (
    <>
      <PageTitle title={page.frontmatter.title} />
      {page.frontmatter.email && (
        <p className="mb-8">
          <a href={`mailto:${page.frontmatter.email}`} className="button button-invert">
            {page.frontmatter.email}
          </a>
        </p>
      )}
      <div className="prose">
        <MDXRemote source={page.body} components={mdxComponents(lang)} />
      </div>
      {/* 联系页在正文之后接留言表单；表单提交到同源的内容服务 */}
      {slug === 'contact' && <ContactForm lang={lang} />}
    </>
  )
}

/** 文库条目页：出处信息块在正文之前。 */
export function LibraryEntryPage({ lang, slug }: SlugProps) {
  const entry = findLibrary(getContent(), slug, lang)
  if (!entry) return null
  const t = messagesFor(lang).library
  const f = entry.frontmatter

  const facts: [string, React.ReactNode][] = [
    [
      t.original,
      <a key="original" href={f.url} target="_blank" rel="noopener noreferrer">
        {f.originalTitle}
      </a>,
    ],
    [t.author, f.author],
    [t.rights, `${t.rightsLabel[f.rights]}${f.rightsNote ? ` · ${f.rightsNote}` : ''}`],
    [t.translation, f.translationNote || t.noTranslation],
    [t.readingLabel, t.reading[f.status]],
  ]
  if (f.publishedAt) facts.splice(2, 0, [t.publishedAt, formatDate(f.publishedAt, lang)])

  return (
    <>
      <PageTitle title={f.title} summary={f.originalTitle} />
      {/* 出处信息块：原文链接、作者、权利与翻译说明都在正文之前 */}
      <dl className="mb-8 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1 text-sm">
        {facts.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-ink-muted">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
        {f.topics.length > 0 && (
          <div className="contents">
            <dt className="text-ink-muted">{t.topics}</dt>
            <dd>{f.topics.join(' / ')}</dd>
          </div>
        )}
      </dl>
      <div className="prose">
        <MDXRemote source={entry.body} components={mdxComponents(lang)} />
      </div>
    </>
  )
}

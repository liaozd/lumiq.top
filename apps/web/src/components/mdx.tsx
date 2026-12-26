import type { Lang } from '@lumiq/shared'

/** 交给 MDX 使用的元素。站外链接一律新窗口打开。 */
export function mdxComponents(lang: Lang) {
  return {
    a: ({ href = '', children, ...rest }: React.AnchorHTMLAttributes<HTMLAnchorElement>) => {
      const external = /^https?:\/\//.test(href)
      return external ? (
        <a href={href} target="_blank" rel="noopener noreferrer" {...rest}>
          {children}
        </a>
      ) : (
        <a href={href} {...rest}>
          {children}
        </a>
      )
    },
    lang,
  }
}

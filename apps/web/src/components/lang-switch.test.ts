import { describe, expect, it } from 'vitest'
import { otherLangHref } from './lang-switch'

const enPaths = ['/en/', '/en/works/a/', '/en/works/']

describe('otherLangHref', () => {
  it('对方有对应页面时切到同一页', () => {
    expect(otherLangHref('/works/a/', 'en', enPaths)).toBe('/en/works/a/')
    expect(otherLangHref('/en/works/a/', 'zh', ['/', '/works/a/'])).toBe('/works/a/')
  })

  it('对方没有这一页时退回对方首页', () => {
    expect(otherLangHref('/library/only-zh/', 'en', enPaths)).toBe('/en/')
    expect(otherLangHref('/about/', 'en', enPaths)).toBe('/en/')
  })

  it('首页对首页', () => {
    expect(otherLangHref('/', 'en', enPaths)).toBe('/en/')
  })
})

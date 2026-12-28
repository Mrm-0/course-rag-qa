import MarkdownIt from 'markdown-it'
import DOMPurify from 'dompurify'

const md = new MarkdownIt({
  html: false,
  linkify: true,
  breaks: true,
})

const defaultLinkOpen =
  md.renderer.rules.link_open ??
  ((tokens, idx, options, _env, self) => self.renderToken(tokens, idx, options))

md.renderer.rules.link_open = (tokens, idx, options, env, self) => {
  tokens[idx].attrSet('target', '_blank')
  tokens[idx].attrSet('rel', 'noopener noreferrer')
  return defaultLinkOpen(tokens, idx, options, env, self)
}

/**
 * 渲染助手回答：Markdown 渲染 + 引用标注 [n] 转为可点击上标 + DOMPurify 消毒。
 * 超出 sources 范围的编号按普通文本保留。
 */
export function renderAssistantMarkdown(content: string, sourceIndexes: number[] = []): string {
  const raw = md.render(content || '')
  const valid = new Set(sourceIndexes)
  const withCitations = raw.replace(/\[(\d{1,2})\](?!\()/g, (match, num: string) => {
    const n = Number(num)
    if (!valid.has(n)) return match
    return `<sup class="cite" data-index="${n}">[${n}]</sup>`
  })
  return DOMPurify.sanitize(withCitations, { ADD_ATTR: ['target'] })
}

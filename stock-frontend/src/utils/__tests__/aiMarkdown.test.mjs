import assert from 'node:assert/strict'
import { test } from 'node:test'
import { renderAiMarkdown } from '../aiMarkdown.js'

test('AI Markdown preserves the report formatting', () => {
  const html = renderAiMarkdown('### 复盘\n\n- **核心观察**\n- 风险提示')
  assert.match(html, /<h3>复盘<\/h3>/)
  assert.match(html, /<li><strong>核心观察<\/strong><\/li>/)
})

test('AI Markdown renders HTML, link labels and image descriptions as text', () => {
  const html = renderAiMarkdown(
    '资料 <span>原文</span> [数据源](https://example.invalid) ![附件](https://example.invalid/sample.png)',
  )
  assert.match(html, /&lt;span&gt;原文&lt;\/span&gt;/)
  assert.match(html, /数据源 附件/)
  assert.doesNotMatch(html, /<span|<a\b|<img\b|example\.invalid/)
})

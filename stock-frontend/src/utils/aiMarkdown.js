import { Marked } from 'marked'

function escapeText(text) {
  return text.replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

const aiMarkdown = new Marked({
  gfm: true,
  renderer: {
    html({ text }) {
      return escapeText(text)
    },
    text({ text, tokens }) {
      return tokens ? this.parser.parseInline(tokens) : escapeText(text)
    },
    link({ tokens }) {
      return this.parser.parseInline(tokens)
    },
    image({ text }) {
      return escapeText(text)
    },
    checkbox({ checked }) {
      return checked ? '☑' : '☐'
    },
  },
})

export function renderAiMarkdown(text, options = {}) {
  return aiMarkdown.parse(text, { breaks: options.breaks === true })
}

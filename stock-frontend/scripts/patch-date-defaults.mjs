import fs from 'fs'
import path from 'path'

const IMPORT = "import { getLatestDate, getDefaultDateRange, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'"

function walk(dir, files = []) {
  for (const f of fs.readdirSync(dir)) {
    const p = path.join(dir, f)
    if (fs.statSync(p).isDirectory()) walk(p, files)
    else if (p.endsWith('.vue')) files.push(p)
  }
  return files
}

const dayPatches = {
  'src/views/SentimentShortTerm.vue': [
    [/const days = ref\(30\)/, 'const days = ref(DEFAULT_QUERY_DAYS)'],
    [/class="days-input"/, 'class="days-input dash-days-input"'],
    [/const getTodayDate = \(\) => \{[\s\S]*?\}\n\nconst currentDate = ref\(getTodayDate\(\)\)/, 'const currentDate = ref(getLatestDate())'],
  ],
  'src/views/SentimentLimitSwitch.vue': [
    [/const today = new Date\(\)\nconst endDate = ref\(`\$\{today\.getFullYear\(\)\}-\$\{String\(today\.getMonth\(\) \+ 1\)\.padStart\(2, '0'\)\}-\$\{String\(today\.getDate\(\)\)\.padStart\(2, '0'\)\}`\)/, 'const endDate = ref(getLatestDate())'],
    [/const days = ref\('30'\)/, "const days = ref(String(DEFAULT_QUERY_DAYS))"],
  ],
  'src/views/CapitalHotMoneyDirection.vue': [
    [/const getTodayDate = \(\) => \{[\s\S]*?\}\n\nconst currentDate = ref\(getTodayDate\(\)\)/, 'const currentDate = ref(getLatestDate())'],
    [/const statDays = ref\(10\)/, 'const statDays = ref(DEFAULT_QUERY_DAYS)'],
    [/class="direction-days-input"/, 'class="direction-days-input dash-days-input"'],
  ],
  'src/views/CapitalHotMoneyStat.vue': [
    [/const statDays = ref\(1\)/, 'const statDays = ref(DEFAULT_QUERY_DAYS)'],
    [/<el-option label="10天" :value="10" \/>/, '<el-option label="10天" :value="10" />\n          <el-option label="15天" :value="15" />'],
    [/class="days-select input-control"/, 'class="days-select filter-days-select input-control"'],
  ],
  'src/views/IndexHotMoneyIncrease.vue': [
    [/const statDays = ref\(5\)/, 'const statDays = ref(DEFAULT_QUERY_DAYS)'],
    [/<el-option label="5天" :value="5" \/>/, '<el-option label="5天" :value="5" />\n            <el-option label="15天" :value="15" />'],
    [/class="days-select"/, 'class="days-select filter-days-select"'],
  ],
  'src/views/DragonTigerList.vue': [
    [/const getYesterday = \(\) => \{[\s\S]*?\}\n\nconst currentDate = ref\(getYesterday\(\)\)/, 'const currentDate = ref(getLatestDate())'],
  ],
  'src/views/LeaderLimitUp.vue': [
    [/const getToday = \(\) => \{[\s\S]*?\}\n\nconst currentDate = ref\(getToday\(\)\)/, 'const currentDate = ref(getLatestDate())'],
  ],
  'src/views/LeaderConsecutive.vue': [
    [/const _formatDate = \(d\) => \{[\s\S]*?\}\nconst _today = new Date\(\)\nconst _start = new Date\(\)\n_start\.setDate\(_start\.getDate\(\) - 30\)\nconst dateRange = ref\(\[_formatDate\(_start\), _formatDate\(_today\)\]\)/, 'const dateRange = ref(getDefaultDateRange(30))'],
  ],
  'src/views/SentimentCycle.vue': [
    [/const _formatDate = \(d\) => \{[\s\S]*?\}\nconst _today = new Date\(\)\nconst _start = new Date\(\)\n_start\.setDate\(_start\.getDate\(\) - 30\)\nconst dateRange = ref\(\[_formatDate\(_start\), _formatDate\(_today\)\]\)/, 'const dateRange = ref(getDefaultDateRange(30))'],
  ],
  'src/views/HotDayExpectation.vue': [
    [/const todayStr = \(\) => \{[\s\S]*?\}\n\nonMounted\(\(\) => \{\n  query\.value\.date = todayStr\(\)/, 'onMounted(() => {\n  query.value.date = getLatestDate()'],
  ],
  'src/views/ThemeHotSectorGrowth.vue': [
    [/const getTodayStr = \(\) => \{[\s\S]*?\}\n\nconst disabledDate/, 'const disabledDate'],
    [/query\.value\.date = getTodayStr\(\)/g, 'query.value.date = getLatestDate()'],
    [/date: getTodayStr\(\)/, 'date: getLatestDate()'],
  ],
  'src/views/ThemeEchelon.vue': [
    [/const getTodayDate = \(\) => \{[\s\S]*?\}\n\nconst currentDate = ref\(getTodayDate\(\)\)/, 'const currentDate = ref(getLatestDate())'],
  ],
  'src/views/ThemeConcept.vue': [
    [/const today = new Date\(\)\.toISOString\(\)\.split\('T'\)\[0\]/g, 'const today = getLatestDate()'],
    [/query\.value\.date = new Date\(\)\.toISOString\(\)\.split\('T'\)\[0\]/g, 'query.value.date = getLatestDate()'],
  ],
  'src/views/NewsIntel.vue': [
    [/const getToday = \(\) => \{[\s\S]*?\}\n\nconst searchDate = ref\(getToday\(\)\)/, 'const searchDate = ref(getLatestDate())'],
  ],
  'src/views/NewsAnalysis.vue': [
    [/const today = new Date\(\)[\s\S]*?return `\$\{year\}-\$\{month\}-\$\{day\}`[\s\S]*?\}\n\nconst queryDate = ref\(formatToday\(\)\)/, 'const queryDate = ref(getLatestDate())'],
  ],
  'src/views/CapitalSealFund.vue': [
    [/const today = new Date\(\)[\s\S]*?selectedDate\.value = `\$\{year\}-\$\{month\}-\$\{day\}`/, 'selectedDate.value = getLatestDate()'],
  ],
  'src/components/capital/HotMoneySidebar.vue': [
    [/const getYesterday = \(\) => \{[\s\S]*?\}\n\nconst queryDate = ref\(getYesterday\(\)\)/, 'const queryDate = ref(getLatestDate())'],
  ],
}

for (const file of walk('src')) {
  if (file.includes('dateDefaults')) continue
  let c = fs.readFileSync(file, 'utf8')
  const orig = c

  c = c.replace(/new Date\(\)\.toISOString\(\)\.slice\(0,\s*10\)/g, 'getLatestDate()')
  c = c.replace(/new Date\(\)\.toISOString\(\)\.split\('T'\)\[0\]/g, 'getLatestDate()')

  const rel = file.replace(/\\/g, '/')
  const patches = dayPatches[rel]
  if (patches) {
    for (const [re, rep] of patches) {
      c = c.replace(re, rep)
    }
  }

  if (c !== orig && !c.includes("from '@/utils/dateDefaults'")) {
    const lines = c.split('\n')
    let lastImport = -1
    for (let i = 0; i < lines.length; i++) {
      if (lines[i].startsWith('import ')) lastImport = i
    }
    if (lastImport >= 0) lines.splice(lastImport + 1, 0, IMPORT)
    c = lines.join('\n')
  }

  if (c !== orig) {
    fs.writeFileSync(file, c)
    console.log('patched', rel)
  }
}

console.log('done')

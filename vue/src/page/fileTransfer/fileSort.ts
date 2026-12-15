import type { FileNodeInfo } from '@/api/files'
import { t } from '@/i18n'
import { shuffle } from 'lodash-es'
import { SearchSelectConv } from 'vue3-ts-util'

export const sortMethodMap = (): Record<SortMethod, string> => ({
  'date-asc': t('sortByDateAscending'),
  'date-desc': t('sortByDateDescending'),
  'name-asc': t('sortByNameAscending'),
  'name-desc': t('sortByNameDescending'),
  'size-asc': t('sortBySizeAscending'),
  'size-desc': t('sortBySizeDescending'),
  'created-time-asc': t('sortByCreatedDateAscending'),
  'created-time-desc': t('sortByCreatedDateDescending'),
  shuffle: t('sortByShuffle')
})
export enum SortMethod {
  DATE_ASC = 'date-asc',
  DATE_DESC = 'date-desc',
  NAME_ASC = 'name-asc',
  NAME_DESC = 'name-desc',
  SIZE_ASC = 'size-asc',
  SIZE_DESC = 'size-desc',
  CREATED_TIME_ASC = 'created-time-asc',
  CREATED_TIME_DESC = 'created-time-desc',
  SHUFFLE = 'shuffle'
}

export const sortMethods = Object.values(SortMethod) as SortMethod[]


export const sortMethodConv: SearchSelectConv<SortMethod> = {
  value: (v) => v,
  text: (v) => sortMethodMap()[v].toLocaleLowerCase()
}
type FileList = FileNodeInfo[]

// One collator for every comparison. `a.localeCompare(b)` with no arguments is
// defined (ECMA-402) as `new Intl.Collator().compare(a, b)`, so the order is
// identical, but localeCompare builds/looks up a collator on every call.
const nameCollator = new Intl.Collator()

type SortKey = number | string

/**
 * Key read once per file. The old comparators parsed dates / lowercased names
 * inside every comparison (~2 * n log n times, each read going through the
 * reactive proxy); a 10k folder took tens of ms per re-sort. Keys are read
 * through the proxy on purpose: a rename mutates `file.name` in place and the
 * computed list must still track it.
 */
const sortKeyOf = (file: FileNodeInfo, method: SortMethod): SortKey => {
  switch (method) {
    case SortMethod.DATE_ASC:
    case SortMethod.DATE_DESC:
      return Date.parse(file.date)
    case SortMethod.CREATED_TIME_ASC:
    case SortMethod.CREATED_TIME_DESC:
      return Date.parse(file.created_time)
    case SortMethod.NAME_ASC:
    case SortMethod.NAME_DESC:
      return file.name.toLowerCase()
    case SortMethod.SIZE_ASC:
    case SortMethod.SIZE_DESC:
      return file.bytes
    default:
      throw new Error(`Invalid sort method: ${method}`)
  }
}

const isDescending = (method: SortMethod) =>
  method === SortMethod.DATE_DESC ||
  method === SortMethod.CREATED_TIME_DESC ||
  method === SortMethod.NAME_DESC ||
  method === SortMethod.SIZE_DESC

export const sortFiles = (files: FileList, method: SortMethod) => {
  if (method === SortMethod.SHUFFLE) {
    const dirs = shuffle(files.filter(v => v.type === 'dir'))
    const items = shuffle(files.filter(v => v.type !== 'dir'))
    return dirs.concat(items)
  }
  const isName = method === SortMethod.NAME_ASC || method === SortMethod.NAME_DESC
  const desc = isDescending(method)
  const entries = files.map((file) => ({
    file,
    isDir: file.type === 'dir' ? 1 : 0,
    key: sortKeyOf(file, method)
  }))
  type Entry = (typeof entries)[number]
  // Same results as before: dirs first, then `a - b` (NaN counts as equal, as
  // Array.prototype.sort does) or the collator; descending swaps the operands,
  // so ties keep their input order in both directions (sort is stable).
  const cmpKey = isName
    ? (a: Entry, b: Entry) => nameCollator.compare(a.key as string, b.key as string)
    : (a: Entry, b: Entry) => (a.key as number) - (b.key as number)
  entries.sort((a, b) => (b.isDir - a.isDir) || (desc ? cmpKey(b, a) : cmpKey(a, b)))
  return entries.map((e) => e.file)
}

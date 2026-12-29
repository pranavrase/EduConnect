export const MAX_MEGABYTES = 10 // the same as in the API

/** Checked here too, so nobody waits for a long upload that will be refused. */
export function checkSize(file) {
  if (file.size > MAX_MEGABYTES * 1024 * 1024) {
    throw new Error(`The file is larger than ${MAX_MEGABYTES} MB`)
  }
}

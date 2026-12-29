/** plural(1, 'student') -> "1 student", plural(2, 'class', 'classes') -> "2 classes" */
export const plural = (count, one, many = `${one}s`) => `${count} ${count === 1 ? one : many}`

/** 1536 -> "2 KB", 2516582 -> "2.4 MB" */
export const fileSize = (bytes) =>
  bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toFixed(1)} MB`

/* Validation-only declaration for removed kernel strncpy(), not a source fix. */
#include <linux/types.h>
extern char *strncpy(char *dest, const char *src, size_t count);

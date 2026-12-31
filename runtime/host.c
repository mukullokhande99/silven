// SPDX-License-Identifier: Apache-2.0
// Experimental hosted ABI. Not a freestanding runtime.
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

extern int32_t silven_entry(void);

_Noreturn void silven_trap(int32_t code) {
    fputs(code == 1 ? "T_OVERFLOW\n" : code == 2 ? "T_DIV_ZERO\n" : "T_UNKNOWN\n", stderr);
    exit(3);
}

int main(void) {
    printf("i32: %" PRId32 "\n", silven_entry());
    return 0;
}

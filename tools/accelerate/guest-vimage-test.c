// SPDX-License-Identifier: GPL-3.0-or-later
#include <Accelerate/vImage.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL %d: %s\n", __LINE__, #x); return 1; } } while (0)
int main(void) {
    enum { W=7, H=3, ROW=32 };
    uint8_t src[ROW*H], dst[ROW*H], color[4]={1,2,3,4}, map[4]={3,1,0,2};
    memset(src,0xa5,sizeof src); memset(dst,0x5a,sizeof dst);
    vImage_Buffer s={src,H,W,ROW}, d={dst,H,W,ROW};
    CHECK(vImageBufferFill_ARGB8888(&s,color,kvImageNoFlags)==kvImageNoError);
    for(int y=0;y<H;y++) {
        for(int x=0;x<W;x++) CHECK(!memcmp(src+y*ROW+4*x,color,4));
        for(int x=4*W;x<ROW;x++) CHECK(src[y*ROW+x]==0xa5);
    }
    for(int y=0;y<H;y++) for(int x=0;x<W*4;x++) src[y*ROW+x]=(uint8_t)(x+31*y);
    CHECK(vImagePermuteChannels_ARGB8888(&s,&d,map,kvImageNoFlags)==kvImageNoError);
    for(int y=0;y<H;y++) {
        for(int x=0;x<W;x++) for(int k=0;k<4;k++) CHECK(dst[y*ROW+4*x+k]==src[y*ROW+4*x+map[k]]);
        for(int x=4*W;x<ROW;x++) CHECK(dst[y*ROW+x]==0x5a);
    }
    uint8_t bad[4]={0,1,2,4};
    CHECK(vImagePermuteChannels_ARGB8888(&s,&d,bad,kvImageNoFlags)==kvImageInvalidParameter);
    puts("PASS guest vImage libyuv fill and permutation");
    return 0;
}

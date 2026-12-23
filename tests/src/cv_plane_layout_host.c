/* SPDX-License-Identifier: GPL-3.0-or-later
 * cc -std=c11 -Wall -Wextra -Werror tests/src/cv_plane_layout_host.c -ldl -o /tmp/cv-layout
 */
#include "../../src/frameworks/CoreVideo/src/CVPlaneLayout.h"
#include <assert.h>
#include <dlfcn.h>
#include <stdio.h>
int main(void) {
	const size_t bytes[]={1,2},hs[]={1,2},vs[]={1,2};
	struct __CVPlane p[3];size_t total;
	assert(darling_cv_layout(641,481,64,2,bytes,hs,vs,p,&total));
	assert(p[0].width==641&&p[0].height==481&&p[0].bytesPerRow==704&&p[0].offset==0);
	assert(p[1].width==321&&p[1].height==241&&p[1].bytesPerRow==704&&p[1].offset%64==0);
	assert(total==p[1].offset+p[1].bytesPerRow*241);
	assert(!darling_cv_layout(SIZE_MAX,1,64,2,bytes,hs,vs,p,&total));
	assert(!darling_cv_layout(1,SIZE_MAX,64,2,bytes,hs,vs,p,&total));
	assert(!darling_cv_layout(640,480,0,2,bytes,hs,vs,p,&total));
	assert(!darling_cv_layout(640,480,64,0,bytes,hs,vs,p,&total));
	assert(darling_cv_packed_size(641,481,4,2688,&total) && total==2688*481);
	assert(!darling_cv_packed_size(641,481,4,2563,&total));
	assert(!darling_cv_packed_size(1,SIZE_MAX,4,4,&total));
	assert(!darling_cv_packed_size(1,1,0,64,&total));
	// Host-only comparison against FFmpeg's public image linesize utility.
	const char *libs[]={"libavutil.so","libavutil.so.60","libavutil.so.59","libavutil.so.58","libavutil.so.57"};
	void *lib=NULL;
	for(size_t i=0;i<sizeof(libs)/sizeof(libs[0])&&!lib;i++) lib=dlopen(libs[i],RTLD_NOW|RTLD_LOCAL);
	assert(lib); // a differential test must not silently skip FFmpeg
	if (lib) {
		int (*pixfmt)(const char*)=(int(*)(const char*))dlsym(lib,"av_get_pix_fmt");
		int (*linesize)(int[4],int,int)=(int(*)(int[4],int,int))dlsym(lib,"av_image_fill_linesizes");
		assert(pixfmt && linesize);
		const char *names[]={"bgra","rgba","rgb24","bgr24","gray","nv12","yuv420p"};
		for(int f=0;f<7;f++) for(int w=1;w<=8193;w+=13) {
			size_t b[]={f<2?4:f<4?3:1, f==5?2:1,1};
			size_t sub[]={1,2,2};
			size_t count=f<5?1:f==5?2:3;
			int lines[4]={0};int fmt=pixfmt(names[f]);
			assert(fmt>=0 && linesize(lines,fmt,w)>=0);
			assert(darling_cv_layout(w,17,1,count,b,sub,sub,p,&total));
			for(size_t i=0;i<count;i++) assert(p[i].bytesPerRow==(size_t)lines[i]);
		}
		dlclose(lib);puts("PASS: FFmpeg linesize comparison for seven formats");
	} else puts("SKIP: libavutil not installed");
	puts("PASS: CoreVideo plane alignment, odd dimensions and overflow bounds");
}

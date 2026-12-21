// Host-side ELF decoding for the two static Linux guest harnesses.
#pragma once
#include <gelf.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <sys/stat.h>

struct guest_elf {
	Elf *file;
	GElf_Ehdr header;
	size_t count;
};

static void guest_elf_close(struct guest_elf *image)
{
	if (image->file)
		elf_end(image->file);
}

// The caller owns fd and maps the segments using its guest address space.
static int guest_elf_open(struct guest_elf *image, int fd, int expected_class)
{
	struct stat st;
	GElf_Ehdr *h = &image->header;
	if (fd < 0 || fstat(fd, &st) || elf_version(EV_CURRENT) == EV_NONE)
		return -1;
	image->file = elf_begin(fd, ELF_C_READ, NULL);
	if (!image->file || !gelf_getehdr(image->file, h) ||
	    gelf_getclass(image->file) != expected_class || h->e_ident[EI_DATA] != ELFDATA2LSB ||
	    h->e_machine != (expected_class == ELFCLASS32 ? EM_386 : EM_X86_64) ||
	    h->e_type != ET_EXEC || elf_getphdrnum(image->file, &image->count) ||
	    image->count > INT_MAX)
		return -1;

	int loads = 0;
	for (size_t i = 0; i < image->count; ++i) {
		GElf_Phdr ph;
		if (!gelf_getphdr(image->file, i, &ph) || ph.p_type == PT_INTERP)
			return -1;
		if (ph.p_type != PT_LOAD)
			continue;
		const GElf_Addr limit = expected_class == ELFCLASS32 ? UINT32_MAX : UINT64_MAX;
		if (ph.p_filesz > ph.p_memsz || ph.p_offset > (GElf_Off)st.st_size ||
		    ph.p_filesz > (GElf_Off)st.st_size - ph.p_offset ||
		    ph.p_vaddr > limit - 4095 || ph.p_memsz > limit - 4095 - ph.p_vaddr)
			return -1;
		++loads;
	}
	return loads ? 0 : -1;
}

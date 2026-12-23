/* SPDX-License-Identifier: GPL-3.0-or-later */
#ifndef DARLING_RESOURCE_FORK_VIEW_H
#define DARLING_RESOURCE_FORK_VIEW_H
#include <stddef.h>
#include <stdint.h>
/* Shared read-only view derived from Darling's existing CarbonCore reader.
 * Format documentation already cited there: Apple's archived More Toolbox
 * resource file format reference. No dependency on resource_dasm or other
 * reverse-engineered implementations. Views borrow the input storage. */
namespace darling_resource_fork {
inline bool inRange(size_t offset, size_t count, size_t length) {
	return offset <= length && count <= length - offset;
}
inline uint16_t be16(const uint8_t* p) { return (uint16_t(p[0]) << 8) | p[1]; }
inline uint32_t be24(const uint8_t* p) { return (uint32_t(p[0]) << 16) | (uint32_t(p[1]) << 8) | p[2]; }
inline uint32_t be32(const uint8_t* p) { return (uint32_t(p[0]) << 24) | (uint32_t(p[1]) << 16) | (uint32_t(p[2]) << 8) | p[3]; }
struct TypeView { uint32_t type; size_t count, refOffset; };
struct ResourceView {
	int16_t id;
	uint8_t attributes;
	const uint8_t* name;
	size_t nameLength;
	const uint8_t* data;
	size_t dataLength;
};
struct ForkView {
	const uint8_t* data = nullptr;
	const uint8_t* map = nullptr;
	size_t dataLength = 0, mapLength = 0, typeOffset = 0, nameOffset = 0, typeCount = 0;
	uint16_t attributes = 0;

	bool open(const uint8_t* mem, size_t length) {
		*this = ForkView();
		if (!mem || !inRange(0, 16, length)) return false;
		size_t dataOffset = be32(mem), mapOffset = be32(mem + 4);
		dataLength = be32(mem + 8); mapLength = be32(mem + 12);
		if (!inRange(dataOffset, dataLength, length) ||
		    !inRange(mapOffset, mapLength, length) || mapLength < 30) return false;
		data = mem + dataOffset; map = mem + mapOffset;
		attributes = be16(map + 22);
		typeOffset = be16(map + 24); nameOffset = be16(map + 26);
		if (!inRange(typeOffset, 2, mapLength) || nameOffset > mapLength) return false;
		size_t field = be16(map + typeOffset);
		typeCount = field == 0xffff ? 0 : field + 1;
		return typeCount <= (mapLength - typeOffset - 2) / 8;
	}

	bool type(size_t i, TypeView& out) const {
		if (i >= typeCount) return false;
		const uint8_t* p = map + typeOffset + 2 + i * 8;
		out = TypeView{be32(p), size_t(be16(p + 4)) + 1, be16(p + 6)};
		return out.refOffset <= mapLength - typeOffset &&
		       out.count <= (mapLength - typeOffset - out.refOffset) / 12;
	}

	bool resource(const TypeView& t, size_t i, ResourceView& out) const {
		if (t.refOffset > mapLength - typeOffset ||
		    t.count > (mapLength - typeOffset - t.refOffset) / 12 || i >= t.count) return false;
		const uint8_t* ref = map + typeOffset + t.refOffset + i * 12;
		out = ResourceView{};
		out.id = static_cast<int16_t>(be16(ref));
		out.attributes = ref[4];
		size_t nameRel = be16(ref + 2);
		if (nameRel != 0xffff) {
			if (nameRel > mapLength - nameOffset ||
			    !inRange(nameOffset + nameRel, 1, mapLength)) return false;
			size_t namePos = nameOffset + nameRel;
			out.nameLength = map[namePos];
			if (!inRange(namePos + 1, out.nameLength, mapLength)) return false;
			out.name = map + namePos + 1;
		}
		size_t offset = be24(ref + 5);
		if (!inRange(offset, 4, dataLength)) return false;
		out.dataLength = be32(data + offset);
		if (!inRange(offset + 4, out.dataLength, dataLength)) return false;
		out.data = data + offset + 4;
		return true;
	}
};
}
#endif

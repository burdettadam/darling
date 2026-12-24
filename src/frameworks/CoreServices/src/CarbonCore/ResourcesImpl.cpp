/*
This file is part of Darling.

Copyright (C) 2020 Lubos Dolezel

Darling is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

Darling is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with Darling.  If not, see <http://www.gnu.org/licenses/>.
*/
#include "ResourcesImpl.h"
#include <CarbonCore/Endian.h>
#include <stdexcept>
#include <sys/mman.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/xattr.h>
#include <memory>
#include <limits>

#include "../../../../include/darling/resource_fork_view.h"

bool Resources::m_createHandles = true;

Resources::Resources(const char* file, SInt8 openMode, bool resourceFork)
: m_file(file), m_resourceFork(resourceFork), m_openMode(openMode), m_attributes(0)
{
	if (openMode != fsWrPerm)
	{
		// Load existing resources
		loadResources();
	}
}

void Resources::loadResources()
{
	if (!m_resourceFork)
	{
		int fd = ::open(m_file.c_str(), O_RDONLY);
		if (fd == -1)
			throw OSErr(fnfErr);

		off_t size = ::lseek(fd, 0, SEEK_END);

		if (size <= 0 || static_cast<uintmax_t>(size) > std::numeric_limits<size_t>::max())
		{
			::close(fd);
			throw OSErr(eofErr);
		}

		void* map = mmap(NULL, size, PROT_READ, MAP_PRIVATE, fd, 0);
		::close(fd);

		if (map == MAP_FAILED)
			throw OSErr(fnfErr);

		try
		{
			loadResources(static_cast<uint8_t*>(map), size);
			::munmap(map, size);
		}
		catch(...)
		{
			::munmap(map, size);
			throw;
		}
	}
	else
	{
		ssize_t s = ::getxattr(m_file.c_str(), "com.apple.ResourceFork", nullptr, 0, 0, 0);
		if (s < 0)
			throw OSErr(eofErr);

		std::unique_ptr<uint8_t[]> buf(new uint8_t[s]);
		s = ::getxattr(m_file.c_str(), "com.apple.ResourceFork", buf.get(), s, 0, 0);
		if (s < 0)
			throw OSErr(eofErr);

		loadResources(buf.get(), s);
	}
}

Resources::ResourceData::ResourceData(ResourceData&& that)
{
	id = that.id;
	type = that.type;
	name = std::move(that.name);
	dataBacking = std::move(that.dataBacking);
	attributes = that.attributes;
	data = that.data;
	parent = that.parent;
	that.data = nullptr;
}

Resources::ResourceData::ResourceData(Handle inData)
{
	this->data = inData;
	dataChanged();
}

Resources::ResourceData::~ResourceData()
{
	if (data)
		DisposeHandle(data);
}

Handle Resources::ResourceData::getHandle()
{
	if (!data)
	{
		// With SetResLoad(false) the handle is handed out empty; LoadResource() or a later Get...Resource() with loading
		// on fills it.
		if (m_createHandles)
		{
			PtrToHand(dataBacking.data(), &data, dataBacking.size());
			flipLoadedData();
		}
		else
			data = NewEmptyHandle();
		parent->m_handleMap.insert({ data, this });
	}
	else if (m_createHandles)
		load();
	return data;
}

void Resources::ResourceData::load()
{
	if (data && !*data)
	{
		// (also gives a zero-length resource its non-NULL block)
		ReallocateHandle(data, dataBacking.size());
		if (!dataBacking.empty())
			memcpy(*data, dataBacking.data(), dataBacking.size());
		flipLoadedData();
	}
}

// The data of a resource file is in big endian order. A type whose data holds numbers has a flipper installed with
// CoreEndianInstallFlipper() for the resource manager domain, which turns the data just read into the byte order of
// the machine; the types without a flipper are handed out as they are in the file.
void Resources::ResourceData::flipLoadedData()
{
	if (data && *data && !dataBacking.empty())
		CoreEndianFlipData('rsrc', type, id, *data, dataBacking.size(), false);
}

void Resources::ResourceData::releaseHandle(bool freeMemory)
{
	if (data)
	{
		if (freeMemory)
			DisposeHandle(data);
		parent->m_handleMap.erase(data);
		data = nullptr;
	}
}

void Resources::ResourceData::dataChanged()
{
	if (data)
		dataBacking.assign(*data, *data + GetHandleSize(data));
}

void Resources::loadResources(const uint8_t* mem, size_t length)
{
	m_resourceTypes.clear();
	m_handleMap.clear();
	m_attributes = 0;
	darling_resource_fork::ForkView fork;
	if (!fork.open(mem, length) || !fork.validate())
		throw OSErr(eofErr);
	m_attributes = static_cast<ResFileAttributes>(fork.attributes);
	for (size_t i = 0; i < fork.typeCount; ++i)
	{
		darling_resource_fork::TypeView type;
		if (!fork.type(i, type))
			throw OSErr(eofErr);
		ResourceTypeData typeData;
		typeData.type = type.type;
		for (size_t j = 0; j < type.count; ++j)
		{
			darling_resource_fork::ResourceView entryView;
			if (!fork.resource(type, j, entryView))
				throw OSErr(eofErr);
			ResourceData res;
			res.id = static_cast<ResID>(entryView.id);
			res.attributes = static_cast<ResAttributes>(entryView.attributes);
			if (entryView.name)
				res.name.assign(reinterpret_cast<const char*>(entryView.name), entryView.nameLength);
			res.dataBacking.assign(entryView.data, entryView.data + entryView.dataLength);
			res.type = type.type;
			res.parent = this;
			typeData.resources.emplace_back(std::make_unique<ResourceData>(std::move(res)));
			ResourceData* entry = typeData.resources.back().get();
			typeData.idMap.emplace(entry->id, entry);
			typeData.nameMap.emplace(entry->name, entry);
		}
		m_resourceTypes.emplace(type.type, std::move(typeData));
	}
}

void Resources::setCreateHandles(bool create)
{
	m_createHandles = create;
}

bool Resources::createHandles()
{
	return m_createHandles;
}

void Resources::add(ResType type, ResID id, const char* name, Handle data)
{
	auto itType = m_resourceTypes.find(type);
	if (itType == m_resourceTypes.end())
	{
		itType = m_resourceTypes.insert({ type, ResourceTypeData{ type } }).first;
	}

	ResourceData rd(data);

	rd.id = id;
	rd.type = type;
	rd.name = name;
	rd.attributes = 0;
	rd.parent = this;

	itType->second.resources.push_back(std::make_unique<ResourceData>(std::move(rd)));

	ResourceData* rdPtr = itType->second.resources.back().get();
	itType->second.idMap.insert({ id, rdPtr });
	itType->second.nameMap.insert({ name, rdPtr });
	m_handleMap.insert({ data, rdPtr });
}

void Resources::remove(Handle data)
{
	auto it = m_handleMap.find(data);
	if (it == m_handleMap.end())
		return;

	auto itType = m_resourceTypes.find(it->second->type);
	if (itType == m_resourceTypes.end())
		return;

	itType->second.idMap.erase(it->second->id);
	itType->second.nameMap.erase(it->second->name);
	m_handleMap.erase(data);

	auto& resources = itType->second.resources;
	for (size_t i = 0; i < resources.size(); i++)
	{
		if (resources[i].get() == it->second)
		{
			resources.erase(resources.begin() + i);
			break;
		}
	}
}

Resources::ResourceData* Resources::dataByHandle(Handle h)
{
	auto it = m_handleMap.find(h);
	if (it == m_handleMap.end())
		return nullptr;
	return it->second;
}

// Both files are newly parsed and have no resource handles yet.
void Resources::addMissingResourcesFrom(Resources& fallback)
{
	for (auto& [type, fallbackData] : fallback.m_resourceTypes)
	{
		auto& typeData = m_resourceTypes.try_emplace(type, ResourceTypeData{ type }).first->second;
		for (auto& resource : fallbackData.resources)
		{
			if (typeData.idMap.count(resource->id))
				continue;

			ResourceData* entry = resource.get();
			entry->parent = this;
			typeData.resources.push_back(std::move(resource));
			typeData.idMap.emplace(entry->id, entry);
			typeData.nameMap.emplace(entry->name, entry);
		}
	}
}

void Resources::save()
{
	// TODO
}

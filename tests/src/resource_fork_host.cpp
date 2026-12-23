/* SPDX-License-Identifier: GPL-3.0-or-later
 * c++ -std=c++11 tests/src/resource_fork_host.cpp \
 * src/buildtools/Rez/ResourceFiles/{ResourceFork,BinaryIO,ResType}.cc -o /tmp/resource-test
 */
#include "../../src/include/darling/resource_fork_view.h"
#include "../../src/buildtools/Rez/ResourceFiles/ResourceFork.h"
#include <sstream>
#include <cassert>
#include <stdexcept>
#include <iostream>
int main() {
	Resources out;
	out.addResource(Resource("TEST",-12,std::string("a\0b",3),"Name",6));
	out.addResource(Resource("DATA",2,"hello"));
	std::stringstream stream(std::ios::in|std::ios::out|std::ios::binary);
	out.writeFork(stream);
	std::string data=stream.str();
	std::stringstream input(std::string("prefix")+data+"trailing bytes");
	input.seekg(6);
	Resources parsed(input);
	assert(parsed.countResources()==2);
	assert(input.tellg()==std::streampos(6+data.size()));
	auto r=parsed.resources.at(ResRef("TEST",-12));
	assert(r.getData()==std::string("a\0b",3)&&r.getName()=="Name"&&r.getAttr()==6);
	darling_resource_fork::ForkView view;
	assert(view.open(reinterpret_cast<const uint8_t*>(data.data()),data.size()) && view.validate());
	for (size_t n=0;n<data.size();++n) {
		assert(!view.open(reinterpret_cast<const uint8_t*>(data.data()),n));
		assert(!view.validate());
	}
	try {
		std::stringstream truncated(data.substr(0,data.size()-1));
		Resources invalid(truncated);assert(false);
	} catch (const std::runtime_error&) {}
	std::cout<<"PASS: resource-fork embedded-stream round trip and all truncations\n";
}

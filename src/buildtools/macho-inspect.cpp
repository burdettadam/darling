/* SPDX-License-Identifier: GPL-3.0-or-later
 * Copyright (C) 2018-2020 Lubos Dolezel (original tool contracts)
 * Host-only Mach-O inspection for Darling. LLVM owns binary decoding.
 * The output contracts are those of Darling's former getuuid.c and elfdep.c.
 */
#include <llvm/BinaryFormat/Magic.h>
#include <llvm/Object/Binary.h>
#include <llvm/Object/MachO.h>
#include <llvm/Object/MachOUniversal.h>
#include <llvm/Support/Error.h>
#include <llvm/Support/raw_ostream.h>
#include <string>

using namespace llvm;
using namespace llvm::object;

namespace {
Error inspect(const MachOObjectFile &object, bool uuidMode, bool classify,
              std::string &output) {
    if (uuidMode) {
        auto uuid = object.getUuid();
        if (uuid.empty())
            return Error::success();
        if (uuid.size() != 16)
            return createStringError(inconvertibleErrorCode(), "invalid UUID length");
        if (!output.empty())
            output += ';';
        constexpr char hex[] = "0123456789ABCDEF";
        for (unsigned i = 0; i < uuid.size(); ++i) {
            if (i == 4 || i == 6 || i == 8 || i == 10)
                output += '-';
            output += hex[uuid[i] >> 4];
            output += hex[uuid[i] & 15];
        }
        return Error::success();
    }

    // Preserve elfdep's first matching __TEXT section, in load-command order.
    // SectionRef provides bounded contents, not raw offsets into a mapping.
    for (const auto &section : object.sections()) {
        auto name = section.getName();
        if (!name)
            return name.takeError();
        StringRef kind;
        if (*name == "__elfname")
            kind = "required";
        else if (*name == "__elfoptional")
            kind = "optional";
        else
            continue;
        if (object.getSectionFinalSegmentName(section.getRawDataRefImpl()) != "__TEXT")
            continue;
        auto contents = section.getContents();
        if (!contents)
            return contents.takeError();
        auto end = contents->find('\0');
        if (end == StringRef::npos)
            return createStringError(inconvertibleErrorCode(), "unterminated ELF dependency");
        if (classify) {
            output += kind.str();
            output += ' ';
        }
        output += contents->take_front(end).str();
        output += '\n';
        break;
    }
    return Error::success();
}

Error inspectBinary(const Binary &binary, bool uuidMode, bool classify,
                    std::string &output) {
    if (auto *object = dyn_cast<MachOObjectFile>(&binary))
        return inspect(*object, uuidMode, classify, output);
    if (auto *universal = dyn_cast<MachOUniversalBinary>(&binary)) {
        for (const auto &slice : universal->objects()) {
            auto object = slice.getAsObjectFile();
            if (!object)
                return object.takeError();
            if (auto error = inspect(**object, uuidMode, classify, output))
                return error;
            if (!uuidMode && !output.empty())
                break;
        }
        return Error::success();
    }
    return createStringError(inconvertibleErrorCode(), "not a Mach-O object");
}
} // namespace

int main(int argc, char **argv) {
#ifdef DARLING_INSPECT_UUID
    constexpr bool uuidMode = true;
    constexpr const char *tool = "getuuid";
#else
    constexpr bool uuidMode = false;
    constexpr const char *tool = "elfdep";
#endif
    bool classify = !uuidMode && argc == 3 && StringRef(argv[1]) == "--classify";
    if (argc != 2 && !classify) {
        errs() << "Usage: " << tool << (uuidMode ? "" : " [--classify]") << " <macho-file>\n";
        return 1;
    }
    auto binary = createBinary(argv[argc - 1]);
    if (!binary) {
        errs() << tool << ": " << toString(binary.takeError()) << '\n';
        // Package scanners skip ordinary non-Mach-O files (status 1), but
        // must fail if a recognized Mach-O image cannot be decoded.
        file_magic magic;
        if (!uuidMode && !identify_magic(argv[argc - 1], magic) &&
            magic >= file_magic::macho_object && magic <= file_magic::macho_universal_binary)
            return 2;
        return 1;
    }
    std::string output;
    if (auto error = inspectBinary(*binary->getBinary(), uuidMode, classify, output)) {
        errs() << tool << ": " << toString(std::move(error)) << '\n';
        return uuidMode || (!binary->getBinary()->isMachO() &&
                            !binary->getBinary()->isMachOUniversalBinary()) ? 1 : 2;
    }
    outs() << output;
    return uuidMode && output.empty() ? 1 : 0;
}

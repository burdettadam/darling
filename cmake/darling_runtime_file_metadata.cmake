# SPDX-License-Identifier: GPL-3.0-or-later
# Native installs belong to their producers. Declare only the physical outputs
# of units installed by this build, independently of the backing file modes.
include_guard(GLOBAL)
include(darling_guest_metadata)

function(_darling_require_runtime_target target)
    if(NOT TARGET "${target}")
        message(FATAL_ERROR "Runtime metadata: missing selected target ${target}")
    endif()
endfunction()

function(_darling_runtime_target component target path mode)
    _darling_require_runtime_target("${target}")
    darling_declare_guest_metadata(PATH "${path}" TYPE file
        UID 0 GID 0 MODE "${mode}" COMPONENT "${component}")
endfunction()

function(_darling_runtime_file component unit target path)
    if("${unit}" IN_LIST DARLING_PREBUILT_UNITS OR "${unit}" IN_LIST DARLING_SKIP_UNITS)
        return()
    endif()
    set(mode 0755)
    if(ARGC EQUAL 5)
        set(mode "${ARGV4}")
    endif()
    _darling_runtime_target("${component}" "${target}" "${path}" "${mode}")
endfunction()

function(_darling_runtime_dirs component)
    foreach(path IN LISTS ARGN)
        darling_declare_guest_metadata(PATH "${path}" TYPE directory
            UID 0 GID 0 MODE 0755 COMPONENT "${component}")
    endforeach()
endfunction()

function(_darling_runtime_data component directory)
    foreach(name IN LISTS ARGN)
        darling_declare_guest_metadata(PATH "${directory}/${name}" TYPE file
            UID 0 GID 0 MODE 0644 COMPONENT "${component}")
    endforeach()
endfunction()

function(darling_declare_sudo_documentation)
    # The selected system package owns these public resources. The examples
    # are ordinary data, distinct from the active files under private/etc.
    _darling_runtime_dirs(cli usr/share/doc/sudo usr/share/examples usr/share/examples/sudo)
    _darling_runtime_data(cli usr/include sudo_plugin.h)
    _darling_runtime_data(cli usr/share/doc/sudo CONTRIBUTING.md CONTRIBUTORS.md ChangeLog
        HISTORY.md LICENSE.md NEWS README.md SECURITY.md TROUBLESHOOTING.md UPGRADE.md)
    _darling_runtime_data(cli usr/share/examples/sudo cvtsudoers.conf pam.conf sudo.conf
        sudo_logsrvd.conf sudoers syslog.conf)
    _darling_runtime_data(cli usr/share/man/man1 cvtsudoers.1)
    _darling_runtime_data(cli usr/share/man/man5 sudo.conf.5 sudo_logsrv.proto.5
        sudo_logsrvd.conf.5 sudo_plugin.5 sudoers.5 sudoers_timestamp.5)
    _darling_runtime_data(cli usr/share/man/man8 sudo.8 sudo_logsrvd.8 sudo_sendlog.8
        sudoreplay.8 visudo.8)
    _darling_cli_link(usr/share/man/man8/sudoedit.8 sudo.8)
endfunction()

function(darling_declare_runtime_data_metadata)
    get_property(selected_producers DIRECTORY PROPERTY SUBDIRECTORIES)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/icu/darling" IN_LIST selected_producers AND NOT DARLING_NO_EXECUTABLES)
        _darling_runtime_dirs(core usr/share/icu)
        _darling_runtime_data(core usr/share/icu icudt78l.dat)
        if(DARLING_PPC)
            _darling_runtime_data(core usr/share/icu icudt78b.dat)
        endif()
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/libiconv" IN_LIST selected_producers)
        include(darling_citrus_tables)
        _darling_runtime_target(system iconv_tool usr/bin/iconv 0755)
        _darling_runtime_dirs(system usr/lib/i18n)
        foreach(module IN ITEMS
            BIG5 DECHanyu DECKanji EUC EUCTW GBK2K HZ ISO2022 JOHAB MSKanji UES UTF1632 UTF7 UTF8
            UTF8MAC VIQR ZW iconv_none iconv_std mapper_646 mapper_none mapper_serial
            mapper_parallel mapper_std mapper_zone)
            _darling_runtime_target(system "libiconv_module_${module}" "usr/lib/i18n/lib${module}.dylib" 0755)
        endforeach()
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/tcsh" IN_LIST selected_producers)
        # The tcsh producer uses "local" and renames each installed catalog.
        _darling_runtime_dirs(system usr/share/local)
        foreach(locale IN ITEMS C de es et fi fr gr it ja pl ru ru_UA)
            set(root "usr/share/local/${locale}")
            _darling_runtime_dirs(system "${root}" "${root}/LC_MESSAGES")
            _darling_runtime_data(system "${root}/LC_MESSAGES" tcsh.cat)
        endforeach()
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/screen" IN_LIST selected_producers)
        _darling_runtime_dirs(cli usr/share/utf8encodings)
        _darling_runtime_data(cli usr/share/utf8encodings 01 02 03 04 18 19 a1 bf c2 c3 c4 c6 c7 c8 cc cd d6)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/system_cmds" IN_LIST selected_producers)
        _darling_runtime_dirs(cli usr/share/recon)
        _darling_runtime_data(cli usr/share/recon zprint.lua)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/misc_cmds" IN_LIST selected_producers)
        _darling_runtime_data(cli usr/share/misc units.lib)
        set(root usr/share/calendar)
        _darling_runtime_dirs(cli "${root}")
        # The two ISO8859-15 directories are explicitly installed empty.
        foreach(locale IN ITEMS de_AT.ISO_8859-15 de_DE.ISO8859-1 de_DE.ISO8859-15 fr_FR.ISO8859-1
                fr_FR.ISO8859-15 hr_HR.ISO8859-2 hu_HU.ISO8859-2 ru_RU.KOI8-R uk_UA.KOI8-U)
            _darling_runtime_dirs(cli "${root}/${locale}")
        endforeach()
        _darling_runtime_data(cli "${root}" calendar.all calendar.australia calendar.birthday
            calendar.christian calendar.computer calendar.croatian calendar.dutch calendar.freebsd
            calendar.french calendar.german calendar.history calendar.holiday calendar.hungarian
            calendar.judaic calendar.lotr calendar.music calendar.newzealand calendar.russian
            calendar.southafrica calendar.ukrainian calendar.usholiday calendar.world)
        _darling_runtime_data(cli "${root}/de_AT.ISO_8859-15" calendar.feiertag)
        _darling_runtime_data(cli "${root}/de_DE.ISO8859-1" calendar.all calendar.feiertag
            calendar.geschichte calendar.kirche calendar.literatur calendar.musik calendar.wissenschaft)
        _darling_runtime_data(cli "${root}/fr_FR.ISO8859-1" calendar.all calendar.fetes calendar.french
            calendar.jferies calendar.proverbes)
        _darling_runtime_data(cli "${root}/hr_HR.ISO8859-2" calendar.all calendar.praznici)
        _darling_runtime_data(cli "${root}/hu_HU.ISO8859-2" calendar.all calendar.nevnapok calendar.unnepek)
        _darling_runtime_data(cli "${root}/ru_RU.KOI8-R" calendar.all calendar.common calendar.holiday
            calendar.military calendar.msk calendar.orthodox calendar.pagan)
        _darling_runtime_data(cli "${root}/uk_UA.KOI8-U" calendar.all calendar.holiday calendar.misc calendar.orthodox)
    endif()
endfunction()

function(_darling_pam_modules)
    if("security" IN_LIST DARLING_PREBUILT_UNITS OR "security" IN_LIST DARLING_SKIP_UNITS)
        return()
    endif()
    darling_declare_guest_metadata(PATH usr/lib/pam TYPE directory
        UID 0 GID 0 MODE 0755 COMPONENT cli_gui_common)
    # OpenPAM installs two ordinary loadable modules. The nested pam_modules
    # producer explicitly installs its modules with read permissions only.
    foreach(module IN ITEMS pam_deny pam_permit)
        _darling_runtime_file(cli_gui_common security "${module}" "usr/lib/pam/${module}.so.2" 0644)
    endforeach()
    foreach(module IN ITEMS pam_akm pam_env pam_group pam_krb5 pam_launchd pam_localauthentication
            pam_mount pam_nologin pam_ntlm pam_opendirectory pam_rootok pam_sacl pam_self
            pam_smartcard pam_tid pam_uwtmp)
        _darling_runtime_file(cli_gui_common security "${module}" "usr/lib/pam/${module}.so.2" 0444)
    endforeach()
endfunction()

function(_darling_cli_programs unit directory)
    foreach(program IN LISTS ARGN)
        _darling_runtime_file(cli "${unit}" "${program}" "${directory}/${program}")
    endforeach()
endfunction()

function(_darling_cli_link path target)
    darling_declare_guest_metadata(PATH "${path}" TYPE symlink TARGET "${target}"
        UID 0 GID 0 MODE 0777 COMPONENT cli)
endfunction()

# For installed executables without individual CMake targets.
function(_darling_cli_executable_files)
    foreach(path IN LISTS ARGN)
        darling_declare_guest_metadata(PATH "${path}" TYPE file UID 0 GID 0 MODE 0755 COMPONENT cli)
    endforeach()
endfunction()

function(darling_declare_sudo_runtime_metadata)
    # Only the ordinary utilities and libraries of the selected package.
    # The privileged entry points, active configuration and state stay separate.
    set(libdir usr/libexec/sudo)
    _darling_runtime_dirs(cli "${libdir}")
    _darling_cli_executable_files(usr/bin/cvtsudoers usr/bin/sudoreplay usr/sbin/visudo
        usr/sbin/sudo_logsrvd usr/sbin/sudo_sendlog "${libdir}/libsudo_util.0.dylib")
    _darling_cli_link("${libdir}/libsudo_util.dylib" libsudo_util.0.dylib)
    _darling_runtime_data(cli "${libdir}" libsudo_util.la)
    foreach(module IN ITEMS audit_json group_file sudo_intercept sudo_noexec sudoers system_group)
        _darling_runtime_data(cli "${libdir}" "${module}.la" "${module}.so")
    endforeach()
endfunction()

# Use the initial policy metadata for both the selected installer and the
# disposable ownership probe, independently of the native backing mode.
function(darling_declare_sudoers_file component path)
    darling_declare_guest_metadata(PATH "${path}" TYPE file
        UID 0 GID 0 MODE 0440 COMPONENT "${component}")
endfunction()

function(darling_declare_sudo_state_directories component prefix)
    darling_declare_guest_metadata(PATH ${prefix}/etc/sudoers.d TYPE directory
        UID 0 GID 0 MODE 0750 COMPONENT "${component}")
    foreach(path IN ITEMS ${prefix}/var/db/sudo ${prefix}/var/run/sudo)
        darling_declare_guest_metadata(PATH "${path}" TYPE directory
            UID 0 GID 0 MODE 0711 COMPONENT "${component}")
    endforeach()
    darling_declare_guest_metadata(PATH ${prefix}/var/db/sudo/lectured TYPE directory
        UID 0 GID 0 MODE 0700 COMPONENT "${component}")
endfunction()

function(darling_declare_sudo_installation_metadata producer)
    # A cache preference alone does not identify a selected installer.
    get_property(selected DIRECTORY "${producer}" PROPERTY DARLING_SUDO_STAGE_SELECTED)
    if(NOT selected)
        return()
    endif()

    # Upstream system layout, with etc and var under their physical guest
    # paths. These entries describe the initial install, never live state.
    darling_declare_guest_metadata(PATH usr/bin/sudo TYPE file UID 0 GID 0 MODE 4755 COMPONENT cli)
    _darling_cli_link(usr/bin/sudoedit sudo)
    _darling_runtime_data(cli private/etc pam.d/sudo sudo.conf sudo_logsrvd.conf)
    foreach(name IN ITEMS sudoers sudoers.dist)
        darling_declare_sudoers_file(cli "private/etc/${name}")
    endforeach()
    darling_declare_sudo_state_directories(cli private)
endfunction()

function(darling_declare_runtime_file_metadata)
    if(NOT DARLING_BUILD_MACHO)
        return()
    endif()
    _darling_runtime_file(core core system_loader usr/lib/dyld)
    _darling_runtime_file(core core coretls usr/lib/libcoretls.dylib)
    _darling_runtime_file(core core system usr/lib/libSystem.B.dylib)
    _darling_runtime_file(core core bsm.0 usr/lib/libbsm.0.dylib)
    _darling_runtime_file(core core edit usr/lib/libedit.3.dylib)
    _darling_runtime_file(core core icucore usr/lib/libicucore.A.dylib)
    _darling_runtime_file(core core ncurses usr/lib/libncurses.5.4.dylib)
    _darling_runtime_file(core core objc usr/lib/libobjc.A.dylib)
    _darling_runtime_file(core core resolv-darwin usr/lib/libresolv.9.dylib)
    _darling_runtime_file(core core z usr/lib/libz.1.dylib)
    _darling_runtime_file(core core commonCrypto usr/lib/system/libcommonCrypto.dylib)
    _darling_runtime_file(core core compiler_rt usr/lib/system/libcompiler_rt.dylib)
    _darling_runtime_file(core core system_copyfile usr/lib/system/libcopyfile.dylib)
    _darling_runtime_file(core core corecrypto usr/lib/system/libcorecrypto.dylib)
    _darling_runtime_file(core core system_dyld usr/lib/system/libdyld.dylib)
    _darling_runtime_file(core core keymgr usr/lib/system/libkeymgr.dylib)
    _darling_runtime_file(core core removefile usr/lib/system/libremovefile.dylib)
    _darling_runtime_file(core core system_asl usr/lib/system/libsystem_asl.dylib)
    _darling_runtime_file(core core system_blocks usr/lib/system/libsystem_blocks.dylib)
    _darling_runtime_file(core core system_c usr/lib/system/libsystem_c.dylib)
    _darling_runtime_file(core core system_configuration usr/lib/system/libsystem_configuration.dylib)
    _darling_runtime_file(core core system_coretls usr/lib/system/libsystem_coretls.dylib)
    _darling_runtime_file(core core system_darwin usr/lib/system/libsystem_darwin.dylib)
    _darling_runtime_file(core core system_eligibility usr/lib/system/libsystem_eligibility.dylib)
    _darling_runtime_file(core core system_info usr/lib/system/libsystem_info.dylib)
    _darling_runtime_file(core core system_kernel usr/lib/system/libsystem_kernel.dylib)
    _darling_runtime_file(core core system_malloc usr/lib/system/libsystem_malloc.dylib)
    _darling_runtime_file(core core system_notify usr/lib/system/libsystem_notify.dylib)
    _darling_runtime_file(core core platform usr/lib/system/libsystem_platform.dylib)
    _darling_runtime_file(core core system_pthread usr/lib/system/libsystem_pthread.dylib)
    _darling_runtime_file(core core system_trace usr/lib/system/libsystem_trace.dylib)
    _darling_runtime_file(core core unwind usr/lib/system/libunwind.dylib)
    _darling_runtime_file(core core xpc usr/lib/system/libxpc.dylib)
    _darling_runtime_file(core libcxxabi cxxabi usr/lib/libc++abi.dylib)
    _darling_runtime_file(core libcxx cxx usr/lib/libc++.1.dylib)
    _darling_runtime_file(core libdispatch libdispatch_shared usr/lib/system/libdispatch.dylib)

    # The native linker is installed by cctools-port before the Mach-O units.
    # A cross build only stages its build tool in the binary tree.
    if(NOT DARLING_CROSS_BUILD)
        if(NOT TARGET "${APPLE_TARGET_TRIPLET_PRIMARY}-ld")
            message(FATAL_ERROR "Runtime metadata: missing native ld producer")
        endif()
        darling_declare_guest_metadata(PATH Library/Developer/DarlingCLT/usr/bin/ld
            TYPE file UID 0 GID 0 MODE 0755 COMPONENT core_native)
    endif()
    if(COMPONENT_system)
        _darling_runtime_file(system bzip2 bz2 usr/lib/libbz2.1.0.dylib)
        _darling_runtime_file(system liblzma lzma usr/lib/liblzma.5.dylib)
        _darling_runtime_file(system libressl-3.3.6 crypto46 usr/lib/libcrypto.46.dylib)
        _darling_runtime_file(system libressl-3.3.6 ssl48 usr/lib/libssl.48.dylib)
        _darling_runtime_file(system bash bash bin/bash)
        if(NOT "bash" IN_LIST DARLING_PREBUILT_UNITS AND NOT "bash" IN_LIST DARLING_SKIP_UNITS)
            darling_declare_guest_metadata(PATH bin/sh TYPE symlink TARGET bash
                UID 0 GID 0 MODE 0777 COMPONENT system)
        endif()
    endif()
    if(COMPONENT_cli)
        _darling_runtime_file(cli libutil util usr/lib/libutil1.0.dylib)
        _darling_cli_programs(text_cmds bin cat ed)
        _darling_cli_programs(text_cmds usr/bin banner col colrm column comm cut csplit expand fold
            fmt head join lam look md5 nl paste pr rev rs sed sort split tail tr ul unexpand uniq
            unvis vis wc)
        _darling_cli_programs(misc_cmds usr/bin calendar ncal cal tsort units leave)
        _darling_cli_programs(shell_cmds bin date echo pwd kill sleep expr)
        _darling_cli_programs(shell_cmds usr/bin env which basename dirname apply nohup getopt true
            false killall mktemp nice printenv printf renice script seq systime shlock id tee time
            uname jot lastcomm lockf logname realpath users what whereis xargs find hexdump hostname
            yes who)
        _darling_cli_programs(shell_cmds usr/libexec path_helper)
        _darling_cli_programs(shell_cmds usr/sbin chroot)
        _darling_cli_programs(file_cmds bin chmod cksum cp dd df du ln ls mkdir mknod mv pax rm
            rmdir stat)
        _darling_cli_programs(file_cmds usr/bin gzip pathchk compress chflags ipcrm mkfifo touch
            truncate)
        _darling_cli_programs(file_cmds usr/sbin chown)
        _darling_runtime_file(cli shell_cmds test-bin bin/test)
        _darling_runtime_file(cli file_cmds install-bin usr/bin/install)
        if(NOT "shell_cmds" IN_LIST DARLING_PREBUILT_UNITS AND NOT "shell_cmds" IN_LIST DARLING_SKIP_UNITS)
            _darling_cli_link(usr/bin/od hexdump)
            _darling_cli_link(usr/bin/groups id)
            _darling_cli_link(usr/bin/whoami id)
        endif()
        if(NOT "file_cmds" IN_LIST DARLING_PREBUILT_UNITS AND NOT "file_cmds" IN_LIST DARLING_SKIP_UNITS)
            _darling_cli_executable_files(bin/zdiff bin/zmore bin/znew bin/zforce bin/gzexe usr/bin/base64 bin/shar)
            _darling_cli_link(usr/bin/chgrp ../sbin/chown)
            _darling_cli_link(bin/unlink rm)
            _darling_cli_link(bin/readlink stat)
            _darling_cli_link(usr/bin/stat ../../bin/stat)
            # Repeated installs of gunzip and gzcat own one path each.
            _darling_cli_link(usr/bin/gunzip gzip)
            _darling_cli_link(usr/bin/gzcat gzip)
            _darling_cli_link(usr/bin/zcat gzip)
            _darling_cli_link(usr/bin/zcmp zdiff)
            _darling_cli_link(usr/bin/zmore zless)
        endif()
    endif()
    if(COMPONENT_cli OR COMPONENT_dev_gui_common)
        _darling_runtime_file(cli_gui_common core coretls_cfhelpers usr/lib/libcoretls_cfhelpers.dylib)
        _darling_runtime_file(cli_gui_common energytrace energytrace usr/lib/libenergytrace.dylib)
        _darling_runtime_file(cli_gui_common libkxld libkxld usr/lib/system/libkxld.dylib)
        _darling_runtime_file(cli_gui_common libxml2 xml2 usr/lib/libxml2.2.dylib)
        _darling_runtime_file(cli_gui_common sqlite sqlite3 usr/lib/libsqlite3.0.dylib)
        _darling_runtime_file(cli_gui_common xar xar usr/lib/libxar.1.dylib)
        _darling_runtime_file(cli_gui_common security pam.2 usr/lib/libpam.2.dylib)
        _darling_pam_modules()
    endif()
endfunction()

# These producers include both ordinary subdirectories and split build units.
# Require the named target only when its installer is part of this build.
function(_darling_external_program component producer target path)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/${producer}" IN_LIST selected_producers)
        _darling_runtime_target("${component}" "${target}" "${path}" 0755)
    endif()
endfunction()

function(_darling_external_programs component producer directory)
    foreach(program IN LISTS ARGN)
        _darling_external_program("${component}" "${producer}" "${program}" "${directory}/${program}")
    endforeach()
endfunction()

function(darling_declare_external_program_metadata)
    get_property(selected_producers DIRECTORY PROPERTY SUBDIRECTORIES)

    _darling_external_programs(cli IOKitTools usr/sbin ioalloccount ioclasscount ioreg)
    _darling_external_programs(cli adv_cmds bin ps stty)
    _darling_external_programs(cli adv_cmds usr/bin cap_mkdb finger gencat last locale lsvfs mklocale tabs
        tty whois)
    _darling_external_program(cli awk awkexe usr/bin/awk)
    _darling_external_programs(cli basic_cmds usr/bin mesg)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/basic_cmds" IN_LIST selected_producers)
        # The basic_cmds write target specifies group tty (DefaultLocalDB
        # GID 4). Record its installer mode only in the guest catalog.
        _darling_require_runtime_target(write)
        darling_declare_guest_metadata(PATH usr/bin/write TYPE file
            UID 0 GID 4 MODE 2755 COMPONENT cli)
    endif()
    _darling_external_programs(cli bc usr/bin bc)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/bc" IN_LIST selected_producers)
        _darling_cli_link(usr/bin/dc bc)
    endif()
    _darling_external_programs(cli bind9 usr/bin delv dig host nslookup nsupdate)
    _darling_external_programs(cli bind9 usr/sbin ddns-confgen)
    _darling_external_programs(cli bomutils usr/bin lsbom mkbom)
    _darling_external_programs(cli darling-dmg usr/bin hdiutil)
    _darling_external_programs(cli darling-dmg usr/libexec darling-dmg-mount)
    _darling_external_programs(cli doc_cmds usr/libexec makewhatis)
    _darling_external_programs(cli DSTools usr/sbin dseditgroup)
    _darling_external_programs(cli dtrace Library/Developer/DarlingCLT/usr/bin usdtheadergen)
    _darling_external_programs(cli dtrace usr/bin dtrace lockstat plockstat)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/dtrace" IN_LIST selected_producers)
        _darling_runtime_dirs(cli usr/lib/dtrace)
        _darling_runtime_data(cli usr/lib/dtrace dt_cpp.h procfs.d swift_arm.d swift_arm64.d swift_x86_64.d)
    endif()
    _darling_external_programs(cli gnudiff usr/bin cmp diff diff3 sdiff)
    _darling_external_programs(cli gpatch usr/bin patch)
    _darling_external_programs(cli grep usr/bin grep)
    _darling_external_programs(cli groff usr/bin addftinfo eqn grn grodvi groff grolbp grolj4 grops grotty
        hpftodit indxbib lkbib lookbib pfbtops pic post-grohtml pre-grohtml refer soelim tbl tfmtodit
        troff)
    _darling_external_programs(cli installer usr/bin installer)
    _darling_external_programs(cli installer usr/sbin installer-journal)
    _darling_external_programs(cli less usr/bin less lessecho)
    _darling_external_programs(cli lsof usr/sbin lsof)
    _darling_external_programs(cli mail_cmds usr/bin biff comsat mail msgs)
    _darling_external_programs(cli man usr/bin man)
    _darling_external_programs(cli nano usr/bin nano)
    _darling_external_programs(cli netcat usr/bin nc)
    _darling_external_programs(cli network_cmds sbin ifconfig ping route rtsol)
    _darling_external_programs(cli network_cmds usr/libexec kdumpd)
    _darling_external_programs(cli network_cmds usr/sbin arp dnctl ndp netstat rarpd rtadvd traceroute)
    _darling_external_programs(cli openssh usr/bin scp sftp ssh ssh-add ssh-agent ssh-keygen ssh-keyscan)
    _darling_external_programs(cli openssh usr/libexec sftp-server ssh-keysign ssh-pkcs11-helper
        sshd-keygen-wrapper ssh-sk-helper sshd-auth sshd-session)
    _darling_external_programs(cli openssh usr/sbin sshd)
    _darling_external_programs(cli patch_cmds usr/bin diffstat)
    _darling_external_programs(cli pcre usr/bin pcregrep pcretest)
    _darling_external_program(cli remote_cmds telnetexe usr/bin/telnet)
    _darling_external_programs(cli remote_cmds usr/bin logger talk wall)
    _darling_external_programs(cli remote_cmds usr/libexec ntalkd telnetd tftp tftpd)
    _darling_external_programs(cli rsync usr/bin rsync)
    _darling_external_programs(cli screen usr/bin screen)
    _darling_external_programs(cli system_cmds bin sync wait4path)
    _darling_external_programs(cli system_cmds sbin dmesg dynamic_pager nologin reboot shutdown)
    _darling_external_program(cli system_cmds login-exe usr/bin/login)
    _darling_external_programs(cli system_cmds usr/bin arch at chpass cpuctl gcore getconf hostinfo iosim
        kpgo latency lsmp ltop mean memory_pressure mslutil newgrp proc_uuid_policy sc_usage stackshot
        trace vm_purgeable_stat vm_stat zlog zprint)
    _darling_external_programs(cli system_cmds usr/lib/system wordexp-helper)
    _darling_external_programs(cli system_cmds usr/libexec atrun getty)
    _darling_external_programs(cli system_cmds usr/sbin ac accton iostat mkfile nvram purge pwd_mkdb sa
        sysctl taskpolicy vifs vipw zdump zic)
    _darling_external_programs(cli top usr/bin top)
    _darling_external_programs(cli zip usr/bin funzip unzip unzipsfx zip zipcloak zipnote zipsplit)

    _darling_external_programs(cli_gui_common foundation usr/bin defaults plutil)
    _darling_external_programs(cli_gui_common foundation usr/sbin filecoordinationd)
    _darling_external_program(cli_gui_common security securitytool_macos usr/bin/security)
    _darling_external_programs(cli_gui_common security usr/libexec secd trustd trustdFileHelper)
    _darling_external_program(cli_gui_common security securityd_exe usr/sbin/securityd)
    _darling_external_program(cli_gui_common xar xarexe usr/bin/xar)

    _darling_external_programs(cli_python_common BerkeleyDB usr/bin db_archive db_checkpoint db_codegen
        db_deadlock db_dump db_hotbackup db_load db_printlog db_recover db_stat db_upgrade db_verify)

    _darling_external_program(core configd darling_configd usr/libexec/configd)
    _darling_external_programs(core corefoundation usr/bin plconvert)
    _darling_external_programs(core libnotify usr/bin notifyutil)
    _darling_external_programs(core libnotify usr/sbin notifyd)
    _darling_external_programs(core mDNSResponder usr/sbin mDNSResponder)
    _darling_external_programs(core ncurses usr/bin clear infocmp tic toe tput tset)
    _darling_external_programs(core syslog usr/bin syslog)
    _darling_external_programs(core syslog usr/sbin aslmanager syslogd)

    _darling_external_programs(system OpenDirectory usr/libexec opendirectoryd)
    _darling_external_programs(system OpenDirectory usr/sbin memberd)
    _darling_external_programs(system crontabs usr/libexec periodic-wrapper)
    _darling_external_programs(system crontabs usr/sbin newsyslog)
    _darling_external_programs(system liblzma usr/bin xz)
    _darling_external_program(system libressl-3.3.6 openssl_3_3_6 usr/bin/openssl)
    _darling_external_programs(system tcsh bin tcsh)
    _darling_external_programs(system unar usr/bin unar lsar)
    _darling_external_programs(system zsh bin zsh)

    if(COMPONENT_cli)
        _darling_external_programs(cli vim usr/bin xxd)
    endif()

    if(NOT DARLING_NO_EXECUTABLES)
        _darling_external_program(cli curl curlexe usr/bin/curl)
        _darling_external_programs(cli file/file usr/bin file)
        _darling_external_program(cli_gui_common sqlite sqlite usr/bin/sqlite3)
        _darling_external_programs(system bzip2 bin bzip2)
        _darling_external_programs(system libarchive/libarchive usr/bin bsdtar cpio)
    endif()
endfunction()

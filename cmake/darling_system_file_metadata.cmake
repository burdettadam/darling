# SPDX-License-Identifier: GPL-3.0-or-later
# Describe the physical lower image only. The selected subdirectories retain
# their own install rules. No account, service or authorization policy is run.
include_guard(GLOBAL)
include(darling_runtime_file_metadata)

function(_darling_user_template)
    # The pinned usertemplate makefile installs the template as root:admin.
    # The guest's DefaultLocalDB admin group has GID 80. Per-user permissions
    # for a home created from the template do not belong on the shared copy.
    set(root "System/Library/User Template")
    darling_declare_guest_metadata(PATH "${root}" TYPE directory UID 0 GID 80 MODE 0755 COMPONENT core)
    foreach(dir IN ITEMS Desktop Documents Downloads Movies Music Pictures Public "Public/Drop Box"
            Library "Library/Application Support" Library/Assistants Library/Audio
            "Library/Audio/MIDI Drivers" Library/Audio/Plug-Ins Library/Audio/Plug-Ins/Components
            Library/Audio/Plug-Ins/Digidesign Library/Audio/Plug-Ins/VST Library/Audio/Sounds
            Library/Audio/Sounds/Alerts Library/Audio/Sounds/Banks "Library/Autosave Information"
            Library/Caches Library/ColorPickers Library/Colors Library/Compositions Library/Favorites
            Library/Fonts "Library/Input Methods" "Library/Internet Plug-Ins" "Library/Keyboard Layouts"
            Library/Logs Library/PreferencePanes Library/Preferences Library/Printers
            "Library/Screen Savers" Library/Services Library/Sounds Library/Spelling)
        darling_declare_guest_metadata(PATH "${root}/${dir}" TYPE directory
            UID 0 GID 80 MODE 0755 COMPONENT core)
    endforeach()
    foreach(file IN ITEMS Desktop/.localized Documents/.localized Downloads/.localized
            Library/Compositions/.localized Library/Favorites/.localized "Library/Input Methods/.localized"
            Library/Preferences/.GlobalPreferences.plist Library/Preferences/com.apple.scheduler.plist
            Library/Preferences/com.apple.screensaver.plist Movies/.localized Music/.localized
            Pictures/.localized Public/.localized "Public/Drop Box/.localized")
        darling_declare_guest_metadata(PATH "${root}/${file}" TYPE file
            UID 0 GID 80 MODE 0644 COMPONENT core)
    endforeach()
endfunction()

function(_darling_private_files)
    _darling_runtime_dirs(system private/etc/newsyslog.d private/etc/paths.d private/var/db/CVMS private/var/msgs)
    _darling_runtime_data(system private/etc afpovertcp.cfg ftpusers gettytab hosts hosts.bridge
        kern_loader.conf manpaths networks paths protocols rpc services shells ttys ttys.embedded update-services.pl)
    _darling_runtime_data(system private/etc/asl com.apple.MessageTracer com.apple.eventmonitor
        com.apple.install com.apple.login.guest com.apple.mail com.apple.performance)
    _darling_runtime_data(system private/etc/newsyslog.d files.conf)
    _darling_runtime_data(system private/etc/paths.d 1000-appleinternal)

    # files/hierarchy.osx and files/hierarchy.not_sim specify these IDs and
    # private modes. Do not use the identity of the user performing the copy.
    darling_declare_guest_metadata(PATH private/var/db/appinstalld TYPE directory
        UID 273 GID 273 MODE 0750 COMPONENT system)
    darling_declare_guest_metadata(PATH private/var/db/diskimagesiod TYPE directory
        UID 271 GID 271 MODE 0750 COMPONENT system)
    darling_declare_guest_metadata(PATH private/var/db/installcoordinationd TYPE directory
        UID 274 GID 274 MODE 0750 COMPONENT system)
    foreach(dir IN ITEMS private/var/root/Library private/var/root/Library/Preferences)
        darling_declare_guest_metadata(PATH "${dir}" TYPE directory UID 0 GID 0 MODE 0700 COMPONENT system)
    endforeach()
    _darling_runtime_data(system private/var/root .forward)
    _darling_runtime_data(system private/var/root/Library .localized)
    _darling_runtime_data(system private/var/root/Library/Preferences LSApplications LSClaimedTypes LSSchemes)
endfunction()

function(_darling_periodic_files)
    _darling_runtime_dirs(system private/etc/defaults private/etc/periodic private/etc/periodic/daily
        private/etc/periodic/weekly private/etc/periodic/monthly)
    _darling_runtime_data(system private/etc newsyslog.conf)
    _darling_runtime_data(system private/etc/defaults periodic.conf)
    _darling_runtime_data(system private/etc/periodic/daily 999.local)
    _darling_runtime_data(system private/etc/periodic/monthly 999.local)
    _darling_runtime_data(system private/etc/periodic/weekly 999.local)
    # crontabs installs periodic.sh via FILES and renames it to periodic.
    _darling_runtime_data(system usr/sbin periodic)
    _darling_runtime_data(system System/Library/LaunchDaemons com.apple.newsyslog.plist
        com.apple.periodic-daily.plist com.apple.periodic-monthly.plist com.apple.periodic-weekly.plist)
endfunction()

function(_darling_system_scripts directory)
    foreach(name IN LISTS ARGN)
        darling_declare_guest_metadata(PATH "${directory}/${name}" TYPE file UID 0 GID 0 MODE 0755 COMPONENT cli)
    endforeach()
endfunction()

function(_darling_service_bundles)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/IOKitUser" IN_LIST selected)
        set(ext System/Library/Extensions)
        set(kext "${ext}/IOHIDFamily.kext")
        set(plugin "${kext}/Contents/PlugIns/IOHIDLib.plugin")
        _darling_runtime_dirs(cli_gui_common "${ext}" "${kext}" "${kext}/Contents"
            "${kext}/Contents/PlugIns" "${plugin}" "${plugin}/Contents" "${plugin}/Contents/MacOS")
        _darling_runtime_data(cli_gui_common "${plugin}/Contents" Info.plist)
        _darling_runtime_target(cli_gui_common IOHIDLib "${plugin}/Contents/MacOS/IOHIDLib" 0755)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/security" IN_LIST selected)
        set(xpc System/Library/Frameworks/Security.framework/Versions/A/XPCServices)
        set(contents "${xpc}/authd.xpc/Contents")
        _darling_runtime_dirs(cli_gui_common "${xpc}" "${xpc}/authd.xpc" "${contents}" "${contents}/MacOS")
        _darling_runtime_target(cli_gui_common authd "${contents}/MacOS/authd" 0755)
        _darling_runtime_data(cli_gui_common "${contents}" Info.plist)
        _darling_runtime_data(cli_gui_common System/Library/Security authorization.plist)
        _darling_runtime_data(cli_gui_common private/etc/asl com.apple.authd)
        _darling_runtime_dirs(cli_gui_common System/Library/LaunchAgents)
        _darling_runtime_data(cli_gui_common System/Library/LaunchAgents com.apple.secd.plist com.apple.trustd.agent.plist)
        _darling_runtime_data(cli_gui_common System/Library/LaunchDaemons com.apple.authd.plist
            com.apple.securityd.plist com.apple.trustd.plist com.apple.trustdFileHelper.plist)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/frameworks/CoreServices" IN_LIST selected)
        set(core System/Library/Frameworks/CoreServices.framework/Versions/A)
        set(support "${core}/Frameworks/LaunchServices.framework/Versions/A/Support")
        darling_declare_guest_metadata(PATH "${core}/Frameworks/LaunchServices.framework/Support"
            TYPE symlink TARGET Versions/Current/Support UID 0 GID 0 MODE 0777 COMPONENT cli_gui_common)
        set(types System/Library/CoreServices/CoreTypes.bundle)
        _darling_runtime_dirs(cli_gui_common "${support}" "${types}" "${types}/Contents")
        _darling_runtime_target(cli_gui_common lsregister "${support}/lsregister" 0755)
        _darling_runtime_target(cli_gui_common launchservicesd System/Library/CoreServices/launchservicesd 0755)
        _darling_runtime_target(cli_gui_common darling_desktop_apps usr/libexec/darling/desktop-apps 0755)
        _darling_runtime_target(cli_gui_common fseventsd usr/sbin/fseventsd 0755)
        _darling_runtime_data(cli_gui_common "${core}/Resources" launchservicesd-schema.sql)
        _darling_runtime_data(cli_gui_common "${types}/Contents" Info.plist)
        _darling_runtime_data(cli_gui_common System/Library/LaunchDaemons com.apple.coreservices.launchservicesd.plist)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/frameworks/DiskArbitration" IN_LIST selected)
        _darling_runtime_target(cli_gui_common diskarbitrationd usr/libexec/diskarbitrationd 0755)
        _darling_runtime_data(cli_gui_common System/Library/LaunchDaemons com.apple.diskarbitrationd.plist)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/private-frameworks/CoreSymbolication" IN_LIST selected)
        _darling_runtime_target(cli_gui_common coresymbolicationd usr/libexec/coresymbolicationd 0755)
        _darling_runtime_data(cli_gui_common System/Library/LaunchDaemons com.apple.coresymbolicationd.plist)
    endif()
endfunction()

function(_darling_selected_data component producer directory)
    if("${CMAKE_CURRENT_SOURCE_DIR}/${producer}" IN_LIST selected)
        _darling_runtime_data("${component}" "${directory}" ${ARGN})
    endif()
endfunction()

function(darling_declare_system_file_metadata)
    # Inspect the configured source directories, including selected framework
    # units. A directory merely present in the checkout is not sufficient.
    get_property(selected DIRECTORY PROPERTY SUBDIRECTORIES)
    foreach(parent IN ITEMS frameworks private-frameworks)
        if("${CMAKE_CURRENT_SOURCE_DIR}/${parent}" IN_LIST selected)
            get_property(children DIRECTORY "${parent}" PROPERTY SUBDIRECTORIES)
            list(APPEND selected ${children})
        endif()
    endforeach()
    _darling_service_bundles()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/usertemplate" IN_LIST selected)
        _darling_user_template()
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/files" IN_LIST selected)
        _darling_private_files()
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/crontabs" IN_LIST selected)
        _darling_periodic_files()
    endif()

    set(daemons System/Library/LaunchDaemons)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/libtrace" IN_LIST selected)
        _darling_runtime_dirs(core private/etc/asl)
        _darling_runtime_data(core private/etc/asl org.puredarwin.os_log.asl)
    endif()
    _darling_selected_data(core external/libedit private/etc inputrc)
    _darling_selected_data(core external/syslog private/etc asl.conf syslog.conf)
    _darling_selected_data(core external/libnotify private/etc notify.conf)
    _darling_selected_data(core external/syslog "${daemons}" com.apple.aslmanager.plist com.apple.syslogd.plist)
    _darling_selected_data(core external/libnotify "${daemons}" com.apple.notifyd.plist)
    _darling_selected_data(core external/configd "${daemons}" com.apple.configd.plist)
    _darling_selected_data(core external/mDNSResponder "${daemons}" com.apple.mDNSResponder.plist)

    _darling_selected_data(system external/bash private/etc bashrc profile)
    _darling_selected_data(system external/tcsh private/etc csh.cshrc csh.login csh.logout)
    _darling_selected_data(system external/zsh private/etc zprofile zshrc)
    _darling_selected_data(system external/OpenDirectory "${daemons}" com.apple.opendirectoryd.plist memberd.plist)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/libressl-3.3.6" IN_LIST selected)
        _darling_runtime_dirs(system private/etc/ssl private/etc/ssl/certs)
        _darling_runtime_data(system private/etc/ssl cert.pem openssl.cnf x509v3.cnf)
    endif()

    if("${CMAKE_CURRENT_SOURCE_DIR}/cfprefsd" IN_LIST selected)
        _darling_runtime_target(cli_gui_common cfprefsd usr/sbin/cfprefsd 0755)
        _darling_runtime_data(cli_gui_common "${daemons}" com.apple.cfprefsd.daemon.plist)
    endif()
    _darling_selected_data(cli_gui_common external/foundation "${daemons}" com.apple.FileCoordination.plist)
    _darling_selected_data(cli_gui_common external/Heimdal "${daemons}" org.darlinghq.kcm-hostsocket.plist)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/openpam" IN_LIST selected)
        _darling_runtime_dirs(cli_gui_common private/etc/pam.d)
        _darling_runtime_data(cli_gui_common private/etc/pam.d other authorization_aks authorization_ctk
            authorization_la authorization_lacont screensaver_aks screensaver_ctk screensaver_la)
    endif()

    _darling_selected_data(cli external/remote_cmds "${daemons}" ntalk.plist tftp.plist)
    _darling_selected_data(cli external/network_cmds private/etc rtadvd.conf)
    _darling_selected_data(cli external/nano private/etc nanorc)
    _darling_selected_data(cli external/screen private/etc screenrc)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/openssl/src" IN_LIST selected)
        _darling_runtime_dirs(cli System/Library/OpenSSL/misc System/Library/OpenSSL/private)
        _darling_runtime_data(cli System/Library/OpenSSL openssl.cnf)
        _darling_runtime_data(cli System/Library/OpenSSL/misc CA.pl CA.sh c_hash c_info c_issuer c_name)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/openssh" IN_LIST selected)
        _darling_runtime_dirs(cli private/etc/ssh)
        _darling_runtime_data(cli private/etc/ssh moduli ssh_config sshd_config)
        _darling_runtime_data(cli private/etc/pam.d sshd)
        _darling_runtime_data(cli System/Library/LaunchAgents com.openssh.ssh-agent.plist)
        _darling_runtime_data(cli "${daemons}" ssh.plist)
        _darling_system_scripts(usr/bin ssh-copy-id)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/system_cmds" IN_LIST selected)
        _darling_runtime_data(cli private/etc/pam.d login login.term)
        _darling_runtime_data(cli "${daemons}" com.apple.atrun.plist)
        _darling_system_scripts(usr/bin pagesize)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/man" IN_LIST selected)
        _darling_runtime_data(cli private/etc man.conf)
        _darling_system_scripts(usr/bin apropos whatis)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/zip" IN_LIST selected)
        _darling_system_scripts(usr/bin zipgrep)
    endif()
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/doc_cmds" IN_LIST selected)
        _darling_system_scripts(usr/libexec makewhatis.local)
    endif()
endfunction()

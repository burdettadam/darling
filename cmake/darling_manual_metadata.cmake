# SPDX-License-Identifier: GPL-3.0-or-later
# Manual pages installed by external producers without resource catalogs.
# Keep the physical names explicit, including renames and literal link text.
include_guard(GLOBAL)
include(darling_guest_metadata)

function(_darling_manual_pages component producer section)
    if(NOT "${CMAKE_CURRENT_SOURCE_DIR}/external/${producer}" IN_LIST selected_producers)
        return()
    endif()
    foreach(page IN LISTS ARGN)
        darling_declare_guest_metadata(PATH "usr/share/man/${section}/${page}" TYPE file
            UID 0 GID 0 MODE 0644 COMPONENT "${component}")
    endforeach()
endfunction()

function(_darling_manual_link component producer section page target)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/${producer}" IN_LIST selected_producers)
        darling_declare_guest_metadata(PATH "usr/share/man/${section}/${page}" TYPE symlink
            TARGET "${target}" UID 0 GID 0 MODE 0777 COMPONENT "${component}")
    endif()
endfunction()

function(darling_declare_manual_metadata)
    # Use CMake's actual selections after add_subdirectory and darling_add_unit.
    # Imported and skipped units have no local installation rules.
    get_property(selected_producers DIRECTORY PROPERTY SUBDIRECTORIES)
    if("${CMAKE_CURRENT_SOURCE_DIR}/external/libkqueue" IN_LIST selected_producers)
        # kqueue.2 is the only producer of this section.
        darling_declare_guest_metadata(PATH usr/share/man/man2 TYPE directory
            UID 0 GID 0 MODE 0755 COMPONENT core)
    endif()

    _darling_manual_pages(cli DSTools man1 dirt.1 dscacheutil.1 dscl.1 dsconfigldap.1 dsmemberutil.1
        lookupd.1 memberd.1)
    _darling_manual_pages(cli DSTools man8 dseditgroup.8 dsenableroot.8 dserr.8 pwpolicy.8)
    _darling_manual_pages(cli IOKitTools man8 ioalloccount.8 ioclasscount.8 ioreg.8)
    _darling_manual_pages(cli adv_cmds man1 cap_mkdb.1 colldef.1 finger.1 gencat.1 last.1 locale.1
        localedef.1 lsvfs.1 mklocale.1 pkill.1 ps.1 stty.1 tabs.1 tty.1 whois.1)
    _darling_manual_pages(cli adv_cmds man5 finger.conf.5)
    _darling_manual_pages(cli awk man1 awk.1)
    _darling_manual_pages(cli basic_cmds man1 mesg.1 write.1)
    _darling_manual_pages(cli bc man1 bc.1 dc.1)
    _darling_manual_pages(cli bind9 man1 delv.1 dig.1 host.1 nslookup.1 nsupdate.1)
    _darling_manual_pages(cli bind9 man8 ddns-confgen.8)
    _darling_manual_link(cli bind9 man8 tsig-keygen.8 ddns-confgen.8)
    _darling_manual_pages(cli doc_cmds man1 intro.1)
    _darling_manual_pages(cli doc_cmds man8 makewhatis.8 makewhatis.local.8)
    _darling_manual_pages(cli gnudiff man1 cmp.1 diff.1 diff3.1 sdiff.1)
    _darling_manual_pages(cli gpatch man1 patch.1)
    _darling_manual_pages(cli grep man1 egrep.1 fgrep.1 grep.1)
    _darling_manual_pages(cli installer man8 installer.8)
    _darling_manual_pages(cli less man1 less.1 lessecho.1)
    _darling_manual_link(cli less man1 more.1 less.1)
    _darling_manual_pages(system libiconv man1 mkcsmapper.1 mkesdb.1)
    _darling_manual_pages(system libiconv man3 iconv.3)
    _darling_manual_pages(cli libpcap man3 pcap.3pcap pcap_activate.3pcap pcap_breakloop.3pcap
        pcap_can_set_rfmon.3pcap pcap_close.3pcap pcap_compile.3pcap pcap_create.3pcap
        pcap_datalink.3pcap pcap_datalink_name_to_val.3pcap pcap_datalink_val_to_name.3pcap
        pcap_dump.3pcap pcap_dump_close.3pcap pcap_dump_file.3pcap pcap_dump_flush.3pcap
        pcap_dump_ftell.3pcap pcap_dump_open.3pcap pcap_file.3pcap pcap_fileno.3pcap
        pcap_findalldevs.3pcap pcap_freecode.3pcap pcap_get_required_select_timeout.3pcap
        pcap_get_selectable_fd.3pcap pcap_get_tstamp_precision.3pcap pcap_geterr.3pcap pcap_init.3pcap
        pcap_inject.3pcap pcap_is_swapped.3pcap pcap_lib_version.3pcap pcap_list_datalinks.3pcap
        pcap_list_tstamp_types.3pcap pcap_lookupdev.3pcap pcap_lookupnet.3pcap pcap_loop.3pcap
        pcap_major_version.3pcap pcap_next_ex.3pcap pcap_offline_filter.3pcap pcap_open_dead.3pcap
        pcap_open_live.3pcap pcap_open_offline.3pcap pcap_set_buffer_size.3pcap pcap_set_datalink.3pcap
        pcap_set_immediate_mode.3pcap pcap_set_promisc.3pcap pcap_set_protocol_linux.3pcap
        pcap_set_rfmon.3pcap pcap_set_snaplen.3pcap pcap_set_timeout.3pcap
        pcap_set_tstamp_precision.3pcap pcap_set_tstamp_type.3pcap pcap_setdirection.3pcap
        pcap_setfilter.3pcap pcap_setnonblock.3pcap pcap_snapshot.3pcap pcap_stats.3pcap
        pcap_statustostr.3pcap pcap_strerror.3pcap pcap_tstamp_type_name_to_val.3pcap
        pcap_tstamp_type_val_to_name.3pcap)
    _darling_manual_pages(cli libutil man3 expand_number.3 getmntopts.3 humanize_number.3 pidfile.3
        realhostname.3 realhostname_sa.3 reexec_to_match_kernel.3 trimdomain.3 wipefs.3)
    _darling_manual_pages(cli libxslt man1 xsltproc.1)
    _darling_manual_pages(cli libxslt man3 libexslt.3 libxslt.3)
    _darling_manual_pages(cli lsof man8 lsof.8)
    _darling_manual_pages(cli mail_cmds man1 biff.1 from.1 mail.1 mailx.1 msgs.1)
    _darling_manual_pages(cli mail_cmds man8 comsat.8)
    _darling_manual_pages(cli man man1 apropos.1 man.1 whatis.1)
    _darling_manual_pages(cli man man5 man.conf.5)
    _darling_manual_pages(cli nano man1 nano.1 rnano.1)
    _darling_manual_pages(cli nano man5 nanorc.5)
    _darling_manual_pages(cli netcat man1 nc.1)
    _darling_manual_pages(cli network_cmds man1 netstat.1)
    _darling_manual_pages(cli network_cmds man5 rtadvd.conf.5)
    _darling_manual_pages(cli network_cmds man8 arp.8 dnctl.8 ifconfig.8 kdumpd.8 ndp.8 ping.8 rarpd.8
        route.8 rtadvd.8 rtsol.8 traceroute.8)
    _darling_manual_pages(cli patch_cmds man1 diffstat.1)
    _darling_manual_pages(cli remote_cmds man1 logger.1 talk.1 telnet.1 tftp.1 wall.1)
    _darling_manual_pages(cli remote_cmds man8 ntalkd.8 telnetd.8 tftpd.8)
    _darling_manual_pages(cli rsync man1 rsync.1)
    _darling_manual_pages(cli screen man1 screen.1)
    _darling_manual_pages(cli system_cmds man1 arch.1 at.1 chpass.1 gcore.1 getconf.1 iosim.1 latency.1
        login.1 lsmp.1 ltop.1 machine.1 memory_pressure.1 mslutil.1 newgrp.1 pagesize.1
        proc_uuid_policy.1 sc_usage.1 trace.1 vm_purgeable_stat.1 vm_stat.1 wait4path.1 zlog.1 zprint.1)
    _darling_manual_link(cli system_cmds man1 atq.1 at.1)
    _darling_manual_link(cli system_cmds man1 atrm.1 at.1)
    _darling_manual_link(cli system_cmds man1 batch.1 at.1)
    _darling_manual_link(cli system_cmds man1 chfn.1 chpass.1)
    _darling_manual_link(cli system_cmds man1 chsh.1 chpass.1)
    _darling_manual_pages(cli system_cmds man5 gettytab.5 nologin.5 sysctl.conf.5 ttys.5)
    _darling_manual_pages(cli system_cmds man8 ac.8 accton.8 atrun.8 cpuctl.8 dmesg.8 dynamic_pager.8
        getty.8 hostinfo.8 iostat.8 mkfile.8 nologin.8 nvram.8 purge.8 pwd_mkdb.8 reboot.8 sa.8
        shutdown.8 sync.8 sysctl.8 taskpolicy.8 vifs.8 vipw.8 zdump.8 zic.8)
    _darling_manual_link(cli system_cmds man8 halt.8 reboot.8)
    _darling_manual_pages(cli top man1 top.1)
    _darling_manual_pages(cli zip man1 funzip.1 unzip.1 unzipsfx.1 zip.1 zipcloak.1 zipgrep.1 zipinfo.1
        zipnote.1 zipsplit.1)

    _darling_manual_pages(cli_gui_common DirectoryService man7 DirectoryServiceAttributes.7)
    _darling_manual_pages(cli_gui_common DirectoryService man8 DirectoryService.8 dspluginhelperd.8)
    _darling_manual_pages(cli_gui_common foundation man1 defaults.1)
    _darling_manual_pages(cli_gui_common libxml2 man1 xml2-config.1)
    _darling_manual_pages(cli_gui_common libxml2 man3 libxml.3)
    _darling_manual_pages(cli_gui_common security man1 security.1)
    _darling_manual_pages(cli_gui_common xar man1 xar.1)

    _darling_manual_pages(cli_python_common BerkeleyDB man1 db_archive.1 db_checkpoint.1 db_deadlock.1
        db_dump.1 db_load.1 db_printlog.1 db_recover.1 db_stat.1 db_upgrade.1 db_verify.1)

    _darling_manual_pages(core bsm man3 au_class.3 au_control.3 au_domain.3 au_errno.3 au_event.3
        au_fcntl_cmd.3 au_free_token.3 au_io.3 au_mask.3 au_open.3 au_socket_type.3 au_token.3 au_user.3
        audit_submit.3 libbsm.3)
    _darling_manual_pages(core bsm man5 audit.log.5 audit_class.5 audit_control.5 audit_event.5
        audit_user.5 audit_warn.5)
    _darling_manual_pages(core dyld man1 dyld.1 dyld_usage.1)
    _darling_manual_pages(core dyld man3 dladdr.3 dlclose.3 dlerror.3 dlopen.3 dlopen_preflight.3 dlsym.3
        dyld.3)
    _darling_manual_pages(core libkqueue man2 kqueue.2)
    _darling_manual_pages(core libnotify man1 notifyutil.1)
    _darling_manual_pages(core libnotify man8 notifyd.8)
    _darling_manual_pages(core syslog man1 syslog.1)
    _darling_manual_pages(core syslog man5 syslog.conf.5)
    _darling_manual_pages(core syslog man8 aslmanager.8 syslogd.8)

    _darling_manual_pages(system OpenDirectory man3 mbr_check_membership.3 mbr_gid_to_uuid.3
        mbr_sid_to_uuid.3 mbr_uid_to_uuid.3 mbr_uuid_to_id.3 mbr_uuid_to_sid.3)
    _darling_manual_pages(system OpenDirectory man8 memberd.8)
    _darling_manual_pages(system bash man1 bash.1 bashbug.1 builtins.1 rbash.1)
    _darling_manual_pages(system bzip2 man1 bzdiff.1 bzgrep.1 bzip2.1 bzmore.1)
    _darling_manual_pages(system crontabs man5 newsyslog.conf.5 periodic.conf.5)
    _darling_manual_pages(system crontabs man8 newsyslog.8 periodic-wrapper.8 periodic.8)
    _darling_manual_pages(system libarchive/libarchive man1 bsdcpio.1 bsdtar.1)
    _darling_manual_link(system libarchive/libarchive man1 cpio.1 bsdcpio.1)
    _darling_manual_link(system libarchive/libarchive man1 tar.1 bsdtar.1)
    _darling_manual_pages(system libarchive/libarchive man3 archive_entry.3 archive_read.3
        archive_read_disk.3 archive_util.3 archive_write.3 archive_write_disk.3 libarchive.3
        libarchive_internals.3)
    _darling_manual_pages(system libarchive/libarchive man5 cpio.5 libarchive-formats.5 mtree.5 tar.5)
    _darling_manual_pages(system libressl-3.3.6 man1 openssl.1)
    _darling_manual_pages(system tcsh man1 tcsh.1)
    _darling_manual_pages(system unar man1 unar.1 lsar.1)
    _darling_manual_pages(system zsh man1 zsh.1 zshall.1 zshbuiltins.1 zshcompctl.1 zshcompsys.1
        zshcompwid.1 zshcontrib.1 zshexpn.1 zshmisc.1 zshmodules.1 zshoptions.1 zshparam.1 zshroadmap.1
        zshtcpsys.1 zshzftpsys.1 zshzle.1)
endfunction()

SUMMARY = "XC Diamond - Xtream Codes client with TMDB details"
MAINTAINER = "Lululla"
SECTION = "base"
PRIORITY = "required"
LICENSE = "proprietary"

require conf/license/license-gplv2.inc

inherit gitpkgv allarch

SRCREV = "${AUTOREV}"
PV = "1.0+git${SRCPV}"
PKGV = "1.0+git${GITPKGV}"
PR = "r0"

SRC_URI = "git://github.com/OwnerPlugins/XCDiamond.git;protocol=https;branch=main"

S = "${WORKDIR}/git"

do_patch[noexec] = "1"
do_configure[noexec] = "1"
do_compile[noexec] = "1"

do_install() {
    install -d ${D}${libdir}/enigma2/python/Plugins/Extensions/XCDiamond

    if [ -d "${S}/usr/lib/enigma2/python/Plugins/Extensions/XCDiamond" ]; then
        cp -rf ${S}/usr/lib/enigma2/python/Plugins/Extensions/XCDiamond/* \
               ${D}${libdir}/enigma2/python/Plugins/Extensions/XCDiamond/
    fi

    # Data folder (servers, settings, favorites...) - created empty, shared with the old XC
    install -d ${D}/etc/enigma2/xc
}

FILES:${PN} = " \
    ${libdir}/enigma2/python/Plugins/Extensions/XCDiamond \
    /etc/enigma2/xc \
"

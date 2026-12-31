# Maintainer: scubba
#
# ewe's cursor themes: Delta Sight and Facet Spine, in white and black. Built
# from the geometry in build.py; no picture is kept in the repository. The
# release workflow rewrites _tag/pkgver and attaches the built package for
# ewe-repo's publish.

pkgname=ewe-cursor-theme
# The git TAG and the pacman pkgver are different strings (a tag may carry
# -beta, an Arch pkgver may not hold a hyphen; 0.1.0beta sorts below 0.1.0).
_tag=v0.1.0-beta
pkgver=0.1.0beta
pkgrel=1
pkgdesc="ewe's cursor themes: Delta Sight and Facet Spine, in white and black"
arch=('any')
url="https://github.com/prj786/ewe-cursors"
license=('GPL-3.0-or-later')
makedepends=('python' 'librsvg' 'xorg-xcursorgen')
source=("$pkgname-$pkgver.tar.gz::$url/archive/refs/tags/$_tag.tar.gz")
sha256sums=('SKIP')

build() {
  cd "$srcdir/ewe-cursors-${_tag#v}"
  python3 build.py
}

check() {
  cd "$srcdir/ewe-cursors-${_tag#v}"
  python3 check.py
}

package() {
  cd "$srcdir/ewe-cursors-${_tag#v}"
  install -d "$pkgdir/usr/share/icons"
  cp -r --no-dereference dist/. "$pkgdir/usr/share/icons/"
  install -Dm644 LICENSE -t "$pkgdir/usr/share/licenses/$pkgname/"
}

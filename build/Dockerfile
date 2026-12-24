# Ubuntu 10.04 (Lucid) build environment for a modern Docker host.
#
#   docker build --target lucid -t retro-lucid-build - < Dockerfile
#   docker run --rm -it retro-lucid-build          (a shell in 2010)
#
# Stage "tools" is a current Ubuntu. It runs debootstrap, which verifies and
# unpacks the original Lucid packages. Stage "lucid" starts from nothing and
# holds only those packages, so anything compiled in it is made by GCC 4.4 and
# linked against glibc 2.11.
#
# Why one 32-bit image builds both architectures: 64-bit Lucid programs call
# into the kernel through the old "vsyscall" page. Many current kernels, WSL2's
# included, have that switched off, and 64-bit Lucid programs then crash as soon
# as they ask for the time. The 32-bit system has no such problem, and its
# compiler makes 64-bit programs with "gcc -m64" against Lucid's 64-bit glibc.

FROM ubuntu:24.04 AS tools
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
        binutils ca-certificates debootstrap python3 ubuntu-keyring \
 && rm -rf /var/lib/apt/lists/*

FROM tools AS bootstrap
ARG MIRROR=http://old-releases.ubuntu.com/ubuntu
# --foreign stops after unpacking. Finishing the job needs programs from Lucid
# itself, which is easier in the next stage, where Lucid is the whole system.
RUN debootstrap --foreign --arch=i386 --variant=buildd --components=main,universe \
        --include=gnupg,gpgv,ubuntu-keyring \
        --keyring=/usr/share/keyrings/ubuntu-archive-removed-keys.gpg \
        lucid /lucid "$MIRROR"

FROM scratch AS lucid
ARG MIRROR=http://old-releases.ubuntu.com/ubuntu
COPY --from=bootstrap /lucid/ /
# The shell has to stay in charge here. Installing Lucid's upstart sends SIGTERM
# to process 1 ("telinit u"). If that were debootstrap, it would obey and quit;
# a shell running as process 1 is not affected.
RUN /debootstrap/debootstrap --second-stage \
 || { tail -n 40 /debootstrap/debootstrap.log; exit 1; }
ENV LC_ALL=C DEBIAN_FRONTEND=noninteractive

# No services in a container: refuse to start them, and stub out upstart.
RUN printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d \
 && chmod 755 /usr/sbin/policy-rc.d \
 && if [ -e /sbin/initctl ]; then \
        dpkg-divert --local --rename --add /sbin/initctl && ln -s /bin/true /sbin/initctl; \
    fi

RUN for pocket in lucid lucid-updates lucid-security; do \
        echo "deb $MIRROR $pocket main universe"; \
    done > /etc/apt/sources.list \
 && apt-get update \
 && apt-get -y dist-upgrade \
 && apt-get -y install --no-install-recommends \
        fakeroot file g++-multilib gcc-multilib gettext patch perl zlib1g-dev \
 && apt-get clean \
 && mkdir -p /work

WORKDIR /work
# Make "uname -m" say i686 instead of the host's x86_64, so configure scripts
# are not misled.
ENTRYPOINT ["/usr/bin/linux32"]
CMD ["/bin/bash"]

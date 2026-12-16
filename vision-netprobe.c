#include <arpa/inet.h>
#include <errno.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <net/if_dl.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <time.h>
#include <unistd.h>

static double now(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec / 1e9;
}

static void fail(const char *s) { perror(s); exit(1); }

static void interfaces(void) {
    struct ifaddrs *all;
    if (getifaddrs(&all)) fail("getifaddrs");
    int fd = socket(AF_INET, SOCK_DGRAM, 0);
    for (struct ifaddrs *p = all; p; p = p->ifa_next) {
        if (!p->ifa_addr) continue;
        int family = p->ifa_addr->sa_family;
        struct ifreq req = {0};
        snprintf(req.ifr_name, sizeof(req.ifr_name), "%s", p->ifa_name);
        int mtu = ioctl(fd, SIOCGIFMTU, &req) ? 0 : req.ifr_mtu;
        char addr[INET6_ADDRSTRLEN];
        if (family == AF_INET || family == AF_INET6) {
            const void *src = family == AF_INET ?
                (void *)&((struct sockaddr_in *)p->ifa_addr)->sin_addr :
                (void *)&((struct sockaddr_in6 *)p->ifa_addr)->sin6_addr;
            inet_ntop(family, src, addr, sizeof(addr));
            printf("%s flags=0x%x mtu=%d %s\n", p->ifa_name, p->ifa_flags, mtu, addr);
        } else if (family == AF_LINK && p->ifa_data) {
            struct if_data *d = p->ifa_data;
            printf("%s link baud=%u ibytes=%u obytes=%u ierrors=%u oerrors=%u\n",
                p->ifa_name, d->ifi_baudrate, d->ifi_ibytes, d->ifi_obytes,
                d->ifi_ierrors, d->ifi_oerrors);
        }
    }
    close(fd);
    freeifaddrs(all);
}

int main(int argc, char **argv) {
    if (argc == 1) { interfaces(); return 0; }
    if (argc != 5 || (strcmp(argv[1], "rx") && strcmp(argv[1], "tx"))) {
        fprintf(stderr, "usage: %s [rx|tx bind-ip port bytes]\n", argv[0]);
        return 2;
    }
    signal(SIGPIPE, SIG_IGN);
    alarm(60);
    int listener = socket(AF_INET, SOCK_STREAM, 0), one = 1;
    if (listener < 0) fail("socket");
    setsockopt(listener, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
    struct sockaddr_in a = {.sin_len=sizeof(a), .sin_family=AF_INET,
        .sin_port=htons(atoi(argv[3]))};
    if (inet_pton(AF_INET, argv[2], &a.sin_addr) != 1) return 2;
    if (bind(listener, (void *)&a, sizeof(a))) fail("bind");
    if (listen(listener, 1)) fail("listen");
    printf("READY %s:%s\n", argv[2], argv[3]); fflush(stdout);
    int fd = accept(listener, NULL, NULL);
    if (fd < 0) fail("accept");
    close(listener);
    const size_t chunk = 1024 * 1024;
    unsigned char *buffer = malloc(chunk);
    if (!buffer) fail("malloc");
    uint32_t state = 0x18324abc;
    for (size_t i=0; i<chunk; i++) {
        state ^= state << 13; state ^= state >> 17; state ^= state << 5;
        buffer[i] = state;
    }
    uint64_t target = strtoull(argv[4], NULL, 10), total = 0;
    int receive = !strcmp(argv[1], "rx");
    double start = now();
    while (total < target) {
        size_t n = target - total < chunk ? target - total : chunk;
        ssize_t got = receive ? read(fd, buffer, n) : write(fd, buffer, n);
        if (got < 0 && errno == EINTR) continue;
        if (got < 0) fail("transfer");
        if (!got) break;
        total += got;
    }
    double seconds = now() - start;
    if (receive) {
        char ack = 'K';
        if (write(fd, &ack, 1) != 1) fail("ack");
    } else {
        shutdown(fd, SHUT_WR);
        char ack;
        if (read(fd, &ack, 1) != 1) fail("ack");
    }
    printf("RESULT bytes=%llu seconds=%.6f MBps=%.3f Mbps=%.3f\n",
        (unsigned long long)total, seconds, total/seconds/1e6, total/seconds/125000);
    free(buffer); close(fd);
    return total == target ? 0 : 1;
}

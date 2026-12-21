#include <cstdlib>
#include <thread>
int main() {
	std::thread worker([] { void* allocation = std::malloc(37); std::free(allocation); });
	worker.join();
	return 0;
}

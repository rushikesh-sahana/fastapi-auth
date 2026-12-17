# import threading
#
# counter = 0
# lock = threading.Lock()
#
# def increment():
#     global counter
#
#     for _ in range(100000):
#         with lock:
#          counter += 1
#
# t1 = threading.Thread(target=increment)
# t2 = threading.Thread(target=increment)
#
# t1.start()
# t2.start()
#
# t1.join()
# t2.join()
#
# print(counter)
#
#
#
import threading

lock = threading.RLock()


def method1():
    with lock:
        print("Method 1 started")
        method2()


def method2():
    with lock:
        print("Method 2 started")


method1()
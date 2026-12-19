CXX ?= g++
CXXFLAGS ?= -O3 -std=c++14 -Wall -Wextra
TARGET ?= nest_solver

all: $(TARGET)

$(TARGET): src/main.cpp src/types.hpp src/json_io.hpp src/geometry.hpp src/verifier.hpp src/preprocess.hpp src/search.hpp
	$(CXX) $(CXXFLAGS) src/main.cpp -o $(TARGET)

clean:
	rm -f $(TARGET) $(TARGET).exe
